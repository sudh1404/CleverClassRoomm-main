import json
import os
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, List

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from app.api.access import course_teacher_id, optional_user
from pydantic import BaseModel, Field

from app.agents.student_chatbot_agent import generate_personalized_student_answer
from app.models.course import Course, Topic
from app.models.enrollment import Enrollment
from app.models.user import User
from app.models.chat_session import ChatSession, ChatTurn as DBChatTurn
from app.utils.file_utils import extract_pages
from app.utils.ocr import OcrError, prepare_file
from app.utils.file_types import UnsupportedFile
from app.storage import persist
from app.rag.chunking import chunk_pages
from app.rag.retriever import Candidate, Hit
from app.rag.store import (
    candidates_from_chunks,
    embed_chunks,
    format_context,
    hits_to_sources,
    search,
)

BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

router = APIRouter()

class ChatTurn(BaseModel):
    role: str
    content: str

class StudentChatRequest(BaseModel):
    student_id: str
    question: str
    course_id: Optional[str] = None
    history: List[ChatTurn] = Field(default_factory=list)
    session_id: Optional[str] = None

# --- Helper Functions ---

async def _resolve_course_for_student(student_id: str, course_id: Optional[str]) -> Optional[str]:
    if course_id:
        enrollment = await Enrollment.find_one(
            Enrollment.student_id == student_id,
            Enrollment.course_id == str(course_id),
        )
        if enrollment:
            return str(course_id)
        course = await Course.get(PydanticObjectId(course_id))
        if course and course_teacher_id(course) == student_id:
            return str(course_id)
        raise HTTPException(status_code=403, detail="Access denied for this course")
    enrollments = await Enrollment.find(Enrollment.student_id == student_id).to_list()
    if not enrollments:
        return None
    return str(enrollments[0].course_id)

async def _build_class_context(course_id: Optional[str]) -> tuple[str, list[dict]]:
    if not course_id:
        return ("No enrolled course context found.", [])
    course = await Course.get(PydanticObjectId(course_id))
    if not course:
        return ("Course context not found.", [])
    topics = await Topic.find(Topic.course_id == str(course_id)).to_list()
    topic_payload = []
    sources: list[dict] = []
    for t in topics[:10]:
        materials = []
        for m in (t.materials or [])[:5]:
            materials.append({"title": m.title, "url": m.url, "type": m.type})
            sources.append({"topic": t.title, "title": m.title, "url": m.url, "type": m.type})
        topic_payload.append({"title": t.title, "description": t.description, "materials": materials})
    context = {"course": {"id": str(course.id), "title": course.title}, "topics": topic_payload}
    return (json.dumps(context, ensure_ascii=True)[:4000], sources)

async def _build_student_snapshot(student_id: str) -> str:
    user = await User.get(PydanticObjectId(student_id))
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")
    profile = user.knowledge_profile or {}
    overall = round(sum(profile.values()) / len(profile), 1) if profile else None
    snapshot = {"name": user.name, "overall_mastery": overall, "tracked_topics": len(profile)}
    return json.dumps(snapshot, ensure_ascii=True)

def _retrieval_query(question: str, previous_user_turns: list[str]) -> str:
    """Make short follow-ups ("explain more", "and why?") searchable by adding the last question."""
    if len(question.split()) < 6 and previous_user_turns:
        return f"{previous_user_turns[-1]} {question}"
    return question


async def _retrieve(question: str, course_id: Optional[str], previous_user_turns: list[str], extra=None):
    hits = await search(_retrieval_query(question, previous_user_turns), course_id=course_id, extra_candidates=extra, k=5)
    hits = _ensure_upload_coverage(hits, extra or [])
    return format_context(hits), hits_to_sources(hits)


def _ensure_upload_coverage(hits: list[Hit], upload_candidates: list[Candidate], min_upload_hits: int = 3) -> list[Hit]:
    """A file the student just attached must always reach the model.

    Broad requests ("help me study this pdf", "summarise this") match no particular passage,
    so search can return nothing from the upload. In that case, add the first passages of the
    file in reading order, which gives the model the document's opening and structure.
    """
    if not upload_candidates:
        return hits
    from_upload = [h for h in hits if h.candidate in upload_candidates]
    if len(from_upload) >= min_upload_hits:
        return hits
    already = {id(h.candidate) for h in hits}
    extra = [
        Hit(candidate=c, score=0.0, bm25_rank=None, vector_rank=None)
        for c in upload_candidates
        if id(c) not in already
    ][: min_upload_hits - len(from_upload)]
    return (from_upload + extra + [h for h in hits if h not in from_upload])[:6]


def _excerpt_answer(answer: str, rag_sources: list[dict]) -> str:
    """When the model is unreachable, still help: show the most relevant passages we found."""
    if not rag_sources:
        return answer
    lines = [answer, "", "Meanwhile, here are the most relevant passages from your materials:", ""]
    for s in rag_sources[:3]:
        page = f", page {s['page']}" if s.get("page") else ""
        lines.append(f"**[{s['citation']}] {s['title']}{page}**")
        lines.append(f"> {s['snippet']}…")
        lines.append("")
    return "\n".join(lines)

# --- Endpoints ---

@router.get("/sessions")
async def list_chat_sessions(student_id: str = "", course_id: Optional[str] = None, user: Optional[User] = Depends(optional_user)):
    query = {"student_id": str(user.id) if user else student_id}
    if course_id:
        query["course_id"] = course_id
    sessions = await ChatSession.find(query).sort("-updated_at").to_list()
    return [{"id": str(s.id), "title": s.title, "updated_at": s.updated_at, "message_count": len(s.messages)} for s in sessions]

@router.get("/sessions/{session_id}")
async def get_chat_session(session_id: str, user: Optional[User] = Depends(optional_user)):
    session = await ChatSession.get(PydanticObjectId(session_id))
    if not session or (user and session.student_id != str(user.id)):
        raise HTTPException(status_code=404, detail="Session not found")
    return session

@router.delete("/sessions/{session_id}")
async def delete_chat_session(session_id: str, user: Optional[User] = Depends(optional_user)):
    session = await ChatSession.get(PydanticObjectId(session_id))
    if not session or (user and session.student_id != str(user.id)):
        raise HTTPException(status_code=404, detail="Session not found")
    await session.delete()
    return {"status": "deleted"}

@router.post("/ask")
async def ask_student_chatbot(payload: StudentChatRequest, user: Optional[User] = Depends(optional_user)):
    try:
        student_id = str(user.id) if user else payload.student_id.strip()
        question = payload.question.strip()
        course_id = await _resolve_course_for_student(student_id, payload.course_id)
        class_context, sources = await _build_class_context(course_id)
        student_snapshot = await _build_student_snapshot(student_id)
        history_text = "\n".join([f"{turn.role}: {turn.content}" for turn in payload.history[-6:]])
        previous_user_turns = [t.content for t in payload.history if t.role == "user"]
        retrieved_context, rag_sources = await _retrieve(question, course_id, previous_user_turns)

        result = await generate_personalized_student_answer(
            question=question,
            student_snapshot=student_snapshot,
            class_context=class_context,
            history=history_text or "No prior turns",
            retrieved_context=retrieved_context,
        )
        answer = result["answer"]
        if result.get("mode") == "fallback":
            answer = _excerpt_answer(answer, rag_sources)

        session = None
        if payload.session_id:
            session = await ChatSession.get(PydanticObjectId(payload.session_id))
        if not session:
            title = question[:40] + ("..." if len(question) > 40 else "")
            session = ChatSession(student_id=student_id, course_id=course_id, title=title, messages=[])
        
        session.messages.append(DBChatTurn(role="user", content=question))
        session.messages.append(DBChatTurn(role="assistant", content=answer))
        session.updated_at = datetime.utcnow()
        await session.save()

        return {"answer": answer, "mode": result.get("mode", "fallback"), "course_id": course_id, "session_id": str(session.id), "sources": rag_sources or sources[:10], "grounded": bool(rag_sources)}
    except HTTPException as e: raise e
    except Exception as err: raise HTTPException(status_code=500, detail=str(err))

@router.post("/ask-with-file")
async def ask_student_chatbot_with_file(
    student_id: str = Form(...),
    question: str = Form(...),
    course_id: Optional[str] = Form(None),
    history: str = Form("[]"),
    session_id: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    user: Optional[User] = Depends(optional_user),
):
    try:
        student_id = str(user.id) if user else student_id.strip()
        question = question.strip()
        resolved_course_id = await _resolve_course_for_student(student_id, course_id)
        if file and resolved_course_id:
            # Only the teacher adds documents to a class; students study their own files in the Study space.
            course = await Course.get(PydanticObjectId(resolved_course_id))
            if not course or course_teacher_id(course) != student_id:
                raise HTTPException(
                    status_code=403,
                    detail="Students can't upload files in a class. Open the Study space to study your own documents.",
                )
        try:
            history_list = json.loads(history)
            history_text = "\n".join([f"{turn.get('role', 'user')}: {turn.get('content', '')}" for turn in history_list[-6:]])
            previous_user_turns = [t.get("content", "") for t in history_list if t.get("role") == "user"]
        except Exception:
            history_text = "No prior turns"
            previous_user_turns = []

        class_context, sources = await _build_class_context(resolved_course_id)
        student_snapshot = await _build_student_snapshot(student_id)

        # The uploaded file is chunked and searched together with the course materials,
        # instead of pasting a truncated copy of the whole file into the prompt.
        upload_candidates = []
        upload_chunk_count = 0
        unreadable_reason = ""
        if file:
            unique_filename = f"{uuid.uuid4()}_{file.filename}"
            upload_path = UPLOAD_DIR / unique_filename
            with open(upload_path, "wb") as buffer: buffer.write(await file.read())
            try:
                prepared = Path(await prepare_file(str(upload_path)))  # images -> PDF, scanned pages -> OCR
            except UnsupportedFile as e:
                print(f"[Tutor] {e}")
                prepared = None
                unreadable_reason = str(e)
            except OcrError as e:
                print(f"[Tutor] {e}")
                # An image was already converted to PDF before OCR failed; use whichever file exists.
                as_pdf = Path(upload_path).with_suffix(".pdf")
                prepared = as_pdf if as_pdf.exists() else Path(upload_path)
            unique_filename = prepared.name if prepared else unique_filename
            if prepared:
                await persist(prepared)
            upload_chunks = chunk_pages(extract_pages(str(prepared))) if prepared else []
            upload_chunk_count = len(upload_chunks)
            vectors = await embed_chunks(upload_chunks)
            upload_candidates = candidates_from_chunks(
                upload_chunks,
                {"topic": "Your upload", "title": file.filename, "url": f"/uploads/{unique_filename}", "type": "upload"},
                vectors,
            )

        retrieved_context, rag_sources = await _retrieve(question, resolved_course_id, previous_user_turns, upload_candidates)
        if file and upload_chunk_count == 0:
            # Tell the model plainly, so it doesn't pretend to have read the file.
            reason = unreadable_reason or "it contained no readable text, even after OCR"
            retrieved_context = (
                f"NOTE: The attached file '{file.filename}' could not be read: {reason} "
                "Tell the student this briefly.\n\n" + retrieved_context
            )

        result = await generate_personalized_student_answer(
            question=question, student_snapshot=student_snapshot, class_context=class_context,
            history=history_text or "No prior turns", retrieved_context=retrieved_context
        )
        answer = result["answer"]
        if result.get("mode") == "fallback":
            answer = _excerpt_answer(answer, rag_sources)

        session = None
        if session_id:
            session = await ChatSession.get(PydanticObjectId(session_id))
        if not session:
            title = question[:40] + ("..." if len(question) > 40 else "")
            session = ChatSession(student_id=student_id, course_id=resolved_course_id, title=title, messages=[])
        
        session.messages.append(DBChatTurn(role="user", content=question))
        session.messages.append(DBChatTurn(role="assistant", content=answer))
        session.updated_at = datetime.utcnow()
        await session.save()

        return {"answer": answer, "mode": result.get("mode", "fallback"), "course_id": resolved_course_id, "session_id": str(session.id), "sources": rag_sources or sources[:10], "grounded": bool(rag_sources), "upload_chunks": upload_chunk_count}
    except HTTPException as e: raise e
    except Exception as err: raise HTTPException(status_code=500, detail=str(err))
