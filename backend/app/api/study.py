"""Study space: upload any document, then chat with it, summarise it, and practise with
flashcards and quizzes generated from it."""
import asyncio
import os
import uuid
from pathlib import Path
from typing import Optional

from beanie import PydanticObjectId
import fitz  # PyMuPDF
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Response, UploadFile
from app.api.access import optional_user
from app.models.user import User
from pydantic import BaseModel

from app.agents.quiz_agent import generate_quiz_with_meta
from app.agents.student_chatbot_agent import generate_personalized_student_answer
from app.llm_client import friendly_error
from app.storage import MAX_UPLOAD_BYTES, MAX_UPLOAD_MB, ensure_local, persist, remove
from app.agents.study_agent import document_text, make_flashcards, summarize_document
from app.models.study_doc import StudyDoc, StudyMessage
from app.rag.retriever import Hit
from app.rag.store import (
    DocChunk,
    _to_candidate,
    delete_course_chunks,
    format_context,
    hits_to_sources,
    index_material,
    search,
)
from app.utils.file_utils import extract_pages
from app.utils.file_types import UnsupportedFile
from app.utils.link_import import LinkError, download
from app.utils.ocr import OcrError, prepare_file, sidecar_path

router = APIRouter()
BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
PUBLIC_API_BASE_URL = os.getenv("PUBLIC_API_BASE_URL", "http://127.0.0.1:8001")
# Prepare one document at a time, so a batch upload doesn't hit the free API tier all at once.
_processing_lock = asyncio.Semaphore(1)


class ChatRequest(BaseModel):
    user_id: str = ""
    question: str


class LinkRequest(BaseModel):
    user_id: str = ""
    url: str


class QuizRequest(BaseModel):
    user_id: str = ""
    num_questions: int = 5
    difficulty: str = "medium"


def _doc_summary(doc: StudyDoc) -> dict:
    return {
        "id": str(doc.id),
        "title": doc.title,
        "filename": doc.filename,
        "url": doc.url,
        "type": Path(doc.file_path).suffix.lower().lstrip("."),  # converted scans/photos/slides are PDFs
        "status": doc.status,
        "error": doc.error,
        "page_count": doc.page_count,
        "chunk_count": doc.chunk_count,
        "has_summary": doc.summary is not None,
        "flashcard_count": len(doc.flashcards or []),
        "created_at": doc.created_at,
    }


def _who(me, user_id: str) -> str:
    """The signed-in user when a session token was sent; otherwise the user_id in the request
    (page images are loaded by <img> tags, which can't send the token)."""
    return str(me.id) if isinstance(me, User) else (user_id or "")


async def _get_owned(doc_id: str, user_id: str, require_ready: bool = False) -> StudyDoc:
    try:
        doc = await StudyDoc.get(PydanticObjectId(doc_id))
    except Exception:
        doc = None
    if not doc or doc.user_id != user_id:
        raise HTTPException(status_code=404, detail="Document not found")
    if require_ready and doc.status != "ready":
        detail = doc.error if doc.status == "failed" else "This document is still being prepared. Try again in a moment."
        raise HTTPException(status_code=409, detail=detail)
    return doc


async def _local_file(doc: StudyDoc) -> str:
    """The document's file on disk (restored from MongoDB if the host's disk was wiped)."""
    local = await ensure_local(doc.file_path)
    if local is None:
        raise HTTPException(status_code=410, detail="This document's file is missing. Please upload it again.")
    return str(local)


@router.post("/upload")
async def upload_document(background_tasks: BackgroundTasks, user_id: str = Form(""), file: UploadFile = File(...), me=Depends(optional_user)):
    user_id = _who(me, user_id)
    """Save the file and return immediately; reading, OCR and indexing run in the background.
    The client polls GET /docs/{id} until status is "ready" (or "failed")."""
    # Any file is accepted: its real type is detected from the contents while it is processed.
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"Files can be up to {MAX_UPLOAD_MB} MB.")
    ext = Path(file.filename or "").suffix.lower()
    raw_path = UPLOAD_DIR / f"{uuid.uuid4()}{ext}"
    raw_path.write_bytes(data)
    await persist(raw_path)  # survive a restart of the host while it is being processed
    doc = StudyDoc(
        user_id=user_id,
        title=Path(file.filename).stem.replace("_", " ").replace("-", " ").strip() or "Untitled",
        filename=file.filename,
        url=f"{PUBLIC_API_BASE_URL}/uploads/{raw_path.name}",
        file_path=str(raw_path),
        status="processing",
    )
    await doc.insert()
    background_tasks.add_task(process_document, str(doc.id))
    return _doc_summary(doc)


async def process_document(doc_id: str) -> None:
    """Convert (images, picture-only slides), OCR scanned pages, count pages and index for search."""
    async with _processing_lock:
        await _process(doc_id)


@router.post("/import-url")
async def import_link(payload: LinkRequest, background_tasks: BackgroundTasks, me=Depends(optional_user)):
    payload.user_id = _who(me, payload.user_id)
    """Study a Google Doc/Slides/Sheet, a Drive file, a web page or any direct file link."""
    url = payload.url.strip()
    if not url.lower().startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Paste a full link starting with http:// or https://")
    doc = StudyDoc(
        user_id=payload.user_id,
        title=url.split("//", 1)[-1][:80],
        filename=url,
        url="",
        file_path="",
        source_link=url,
        status="processing",
    )
    await doc.insert()
    background_tasks.add_task(process_document, str(doc.id))
    return _doc_summary(doc)


async def _process(doc_id: str) -> None:
    doc = await StudyDoc.get(PydanticObjectId(doc_id))
    if not doc:
        return
    try:
        if doc.source_link and not doc.file_path:
            downloaded, title = await download(doc.source_link, UPLOAD_DIR / str(uuid.uuid4()))
            doc.file_path, doc.title = str(downloaded), title or doc.title
        original = await ensure_local(doc.file_path)
        if original is None:
            raise OcrError("The uploaded file was lost before it could be processed. Please upload it again.")
        path = Path(await prepare_file(str(original)))
        pages = await asyncio.to_thread(extract_pages, str(path))
        if not any(text.strip() for _, text in pages):
            raise OcrError("Couldn't find any text in this file, even with OCR. Try a clearer scan or photo.")
        doc.file_path = str(path)
        doc.url = f"{PUBLIC_API_BASE_URL}/uploads/{path.name}"
        doc.page_count = len(pages)
        doc.chunk_count = await index_material(doc.index_key, None, "", doc.title, doc.url, str(path))
        await persist(path)  # the final file and its OCR text, so they survive restarts
        if path.name != original.name:
            await remove(original)  # the raw upload was converted (image, slides, wrong name)
        doc.status = "ready"
        doc.error = None
    except (OcrError, UnsupportedFile, LinkError) as e:
        doc.status, doc.error = "failed", str(e)
    except Exception as e:  # never leave a document stuck in "processing"
        print(f"[Study] Processing {doc.filename} failed: {e}")
        doc.status, doc.error = "failed", f"Processing failed: {str(e)[:200]}"
    await doc.save()


@router.get("/docs")
async def list_documents(user_id: str = "", me=Depends(optional_user)):
    user_id = _who(me, user_id)
    docs = await StudyDoc.find(StudyDoc.user_id == user_id).sort("-created_at").to_list()
    return [_doc_summary(d) for d in docs]


@router.get("/docs/{doc_id}")
async def get_document(doc_id: str, user_id: str = "", me=Depends(optional_user)):
    user_id = _who(me, user_id)
    doc = await _get_owned(doc_id, user_id)
    return {**_doc_summary(doc), "summary": doc.summary, "flashcards": doc.flashcards, "messages": doc.messages}


@router.get("/docs/{doc_id}/pages/{page}")
async def render_page(doc_id: str, page: int, user_id: str = "", zoom: float = 1.6, me=Depends(optional_user)):
    user_id = _who(me, user_id)
    """Render one PDF page as a PNG, so the viewer looks the same in every browser."""
    doc = await _get_owned(doc_id, user_id, require_ready=True)
    if not doc.file_path.lower().endswith(".pdf") or not 1 <= page <= doc.page_count:
        raise HTTPException(status_code=404, detail="Page not found")
    file_path = await _local_file(doc)

    def render() -> bytes:
        with fitz.open(file_path) as pdf:
            return pdf[page - 1].get_pixmap(matrix=fitz.Matrix(zoom, zoom)).tobytes("png")

    png = await asyncio.to_thread(render)  # rendering is CPU work; keep the server responsive
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.get("/docs/{doc_id}/text")
async def document_pages(doc_id: str, user_id: str = "", me=Depends(optional_user)):
    user_id = _who(me, user_id)
    """The document's text page by page, for previewing formats that aren't PDFs (Word, web pages, ...)."""
    doc = await _get_owned(doc_id, user_id, require_ready=True)
    pages = await asyncio.to_thread(extract_pages, await _local_file(doc))
    return [{"page": n, "text": t[:20_000]} for n, t in pages[:300]]


@router.delete("/docs/{doc_id}")
async def delete_document(doc_id: str, user_id: str = "", me=Depends(optional_user)):
    user_id = _who(me, user_id)
    doc = await _get_owned(doc_id, user_id)
    await delete_course_chunks(doc.index_key)
    if doc.file_path:
        await remove(doc.file_path)
    await doc.delete()
    return {"status": "deleted"}


async def _retrieve_for_doc(doc: StudyDoc, query: str) -> list[Hit]:
    hits = await search(query, course_id=doc.index_key, k=5)
    if len(hits) >= 3:
        return hits
    # Broad requests ("summarise this", "help me study") match no single passage:
    # add the opening passages of the document so the model always sees it.
    opening = await DocChunk.find(DocChunk.course_id == doc.index_key).sort("+page", "+chunk_index").limit(4).to_list()
    seen = {h.candidate.text for h in hits}
    extra = [Hit(_to_candidate(c), 0.0, None, None) for c in opening if c.text not in seen]
    return (hits + extra)[:5]


@router.post("/docs/{doc_id}/chat")
async def chat_with_document(doc_id: str, payload: ChatRequest, me=Depends(optional_user)):
    payload.user_id = _who(me, payload.user_id)
    doc = await _get_owned(doc_id, payload.user_id, require_ready=True)
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Ask a question")

    previous = [m.content for m in doc.messages if m.role == "user"]
    query = f"{previous[-1]} {question}" if len(question.split()) < 6 and previous else question
    hits = await _retrieve_for_doc(doc, query)
    sources = hits_to_sources(hits)
    history = "\n".join(f"{m.role}: {m.content}" for m in doc.messages[-6:]) or "No prior turns"

    result = await generate_personalized_student_answer(
        question=question,
        student_snapshot='{"context": "The student is studying a document they uploaded."}',
        class_context=f'{{"document": "{doc.title}", "pages": {doc.page_count}}}',
        history=history,
        retrieved_context=format_context(hits),
    )
    answer = result["answer"]
    if result.get("mode") == "fallback" and sources:
        snippets = "\n\n".join(f"**[{s['citation']}] page {s['page']}**\n> {s['snippet']}…" for s in sources[:3])
        answer = f"{answer}\n\nMeanwhile, here are the most relevant passages:\n\n{snippets}"

    doc.messages.append(StudyMessage(role="user", content=question))
    doc.messages.append(StudyMessage(role="assistant", content=answer, sources=sources))
    await doc.save()
    return {"answer": answer, "sources": sources, "mode": result.get("mode")}


@router.delete("/docs/{doc_id}/chat")
async def clear_chat(doc_id: str, user_id: str = "", me=Depends(optional_user)):
    user_id = _who(me, user_id)
    doc = await _get_owned(doc_id, user_id)
    doc.messages = []
    await doc.save()
    return {"status": "cleared"}


@router.post("/docs/{doc_id}/summary")
async def get_summary(doc_id: str, user_id: str = "", refresh: bool = False, me=Depends(optional_user)):
    user_id = _who(me, user_id)
    doc = await _get_owned(doc_id, user_id, require_ready=True)
    if doc.summary is None or refresh:
        try:
            doc.summary = await summarize_document(await _local_file(doc))
        except Exception as e:
            print(f"[Study] Summary failed: {e}")
            raise HTTPException(status_code=502, detail=f"Couldn't summarise: {friendly_error(e)}")
        await doc.save()
    return doc.summary


@router.post("/docs/{doc_id}/flashcards")
async def get_flashcards(doc_id: str, user_id: str = "", count: int = 12, refresh: bool = False, me=Depends(optional_user)):
    user_id = _who(me, user_id)
    doc = await _get_owned(doc_id, user_id, require_ready=True)
    if not doc.flashcards or refresh:
        try:
            doc.flashcards = await make_flashcards(await _local_file(doc), count=max(4, min(count, 30)))
        except Exception as e:
            print(f"[Study] Flashcards failed: {e}")
            raise HTTPException(status_code=502, detail=f"Couldn't make flashcards: {friendly_error(e)}")
        await doc.save()
    return doc.flashcards


@router.post("/docs/{doc_id}/quiz")
async def make_quiz(doc_id: str, payload: QuizRequest, me=Depends(optional_user)):
    payload.user_id = _who(me, payload.user_id)
    doc = await _get_owned(doc_id, payload.user_id, require_ready=True)
    context = await asyncio.to_thread(document_text, await _local_file(doc), 60_000)
    questions, meta = await generate_quiz_with_meta(
        doc.title, max(1, min(payload.num_questions, 15)), payload.difficulty, context=context
    )
    if meta["source"] == "fallback":
        reason = meta["issues"][-1] if meta.get("issues") else ""
        detail = friendly_error(RuntimeError(reason)) if reason else "Try again in a minute."
        raise HTTPException(status_code=502, detail=f"Couldn't make a quiz: {detail}")
    return {"questions": questions, "source": meta["source"]}
