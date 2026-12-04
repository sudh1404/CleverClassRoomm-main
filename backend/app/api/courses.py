import asyncio
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, UploadFile, File, Form
import shutil
import uuid
import os
from pathlib import Path
from pydantic import BaseModel
from typing import List, Optional
from app.models.course import Course, Topic, Material
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole
from beanie import PydanticObjectId
from app.utils.file_types import UnsupportedFile
from app.utils.ocr import convert_file
from app.storage import persist
from app.api.access import (
    course_role,
    course_teacher_id,
    current_user,
    is_teacher_account,
    optional_user,
    public_base_url,
    require_course_teacher,
    role_value,
)
from app.rag.store import (
    DocChunk,
    delete_course_chunks,
    delete_material_chunks,
    index_material,
    local_path_for_url,
)

router = APIRouter()
BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
PUBLIC_API_BASE_URL = os.getenv("PUBLIC_API_BASE_URL", "http://127.0.0.1:8000")

class CourseCreate(BaseModel):
    title: str
    description: str
    teacher_id: Optional[PydanticObjectId] = None  # ignored: the signed-in user is the teacher

class TopicCreate(BaseModel):
    title: str
    description: Optional[str] = None
    parent_topic_id: Optional[PydanticObjectId] = None


class JoinCourseRequest(BaseModel):
    student_id: Optional[PydanticObjectId] = None


class JoinByCodeRequest(BaseModel):
    user_id: Optional[PydanticObjectId] = None
    join_code: str


async def _get_user(user_id: PydanticObjectId) -> User:
    user = await User.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

def _serialize_course(course: Course) -> dict:
    teacher_id = ""
    # Extract ID from teacher Link
    t = getattr(course, "teacher", None)
    if t:
        if isinstance(t, PydanticObjectId):
            teacher_id = str(t)
        elif hasattr(t, "id"):
            teacher_id = str(t.id)
        elif hasattr(t, "ref") and hasattr(t.ref, "id"):
            teacher_id = str(t.ref.id)
    
    return {
        "_id": str(course.id),
        "title": course.title,
        "description": course.description,
        "teacher_id": teacher_id,
        "join_code": course.join_code,
    }


@router.post("")
async def create_course(course_data: CourseCreate, creator: User = Depends(current_user)):
    if not is_teacher_account(creator):
        raise HTTPException(status_code=403, detail="Only teacher accounts can create classes. Ask your teacher for a class code instead.")

    course = Course(
        title=course_data.title,
        description=course_data.description,
        teacher=creator
    )
    await course.insert()
    return {"_id": str(course.id), "title": course.title, "description": course.description, "join_code": course.join_code}

@router.get("")
async def list_courses():
    courses = await Course.find_all().to_list()
    return [_serialize_course(c) for c in courses]


# NOTE: This MUST be registered before /{course_id} to avoid route shadowing
@router.get("/student/{student_id}")
async def get_student_courses(student_id: PydanticObjectId):
    # Support both string and ObjectId-shaped historic records.
    enrollments = await Enrollment.find(
        {
            "$or": [
                {"student_id": str(student_id)},
                {"student_id": student_id},
            ]
        }
    ).to_list()
    if not enrollments:
        return []

    course_ids = []
    for record in enrollments:
        try:
            course_ids.append(PydanticObjectId(record.course_id))
        except Exception:
            if isinstance(record.course_id, PydanticObjectId):
                course_ids.append(record.course_id)

    if not course_ids:
        return []

    courses = await Course.find({"_id": {"$in": course_ids}}).to_list()
    return [_serialize_course(c) for c in courses]


@router.get("/{course_id}")
async def get_course(course_id: PydanticObjectId, user: Optional[User] = Depends(optional_user)):
    course = await Course.get(course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    data = _serialize_course(course)
    data["my_role"] = await course_role(course, user)  # "teacher", "student" or "none"
    if data["my_role"] != "teacher":
        data.pop("join_code", None)  # only the teacher hands out the code
    return data


@router.post("/{course_id}/topics")
async def add_topic(course_id: PydanticObjectId, topic_data: TopicCreate, user: User = Depends(current_user)):
    await require_course_teacher(course_id, user)

    topic = Topic(
        title=topic_data.title,
        description=topic_data.description,
        parent_topic_id=str(topic_data.parent_topic_id) if topic_data.parent_topic_id else None,
        course_id=str(course_id)
    )
    await topic.insert()
    return topic

@router.post("/{course_id}/topics/{topic_id}/materials")
async def add_material(course_id: PydanticObjectId, topic_id: PydanticObjectId, material: Material, user: User = Depends(current_user)):
    await require_course_teacher(course_id, user)
    topic = await Topic.get(topic_id)
    if not topic or topic.course_id != str(course_id):
        raise HTTPException(status_code=404, detail="Topic not found or course mismatch")
    
    if not hasattr(topic, 'materials') or topic.materials is None:
        topic.materials = []
        
    topic.materials.append(material)
    await topic.save()
    return topic


@router.post("/{course_id}/topics/{topic_id}/upload-material")
async def upload_material(
    course_id: str,
    topic_id: PydanticObjectId,
    background_tasks: BackgroundTasks,
    request: Request,
    topic_title: str = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(current_user),
):
    await require_course_teacher(course_id, user)
    topic = await Topic.get(topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # Save file
    file_ext = os.path.splitext(file.filename or "")[1]
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    upload_path = UPLOAD_DIR / unique_filename
    
    with open(upload_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Detect the real file type (the extension may be wrong or missing) and convert images,
    # picture-only slides and old Office files to PDF. Scanned pages are read later, when indexing.
    try:
        upload_path = Path(await asyncio.to_thread(convert_file, str(upload_path)))
    except UnsupportedFile as e:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(e))
    unique_filename = upload_path.name
    await persist(upload_path)  # keep a copy in MongoDB (free hosts wipe their disks)
    file_url = f"{public_base_url(request, PUBLIC_API_BASE_URL)}/uploads/{unique_filename}"
    
    if not hasattr(topic, 'materials') or topic.materials is None:
        topic.materials = []
        
    material = Material(title=topic_title or file.filename, url=file_url, type=upload_path.suffix.lstrip(".") or "file")
    topic.materials.append(material)
    await topic.save()

    # Index the PDF for the RAG tutor in the background, so the upload returns immediately.
    background_tasks.add_task(
        index_material, course_id, str(topic.id), topic.title, material.title, file_url, str(upload_path)
    )
    return topic

@router.post("/{course_id}/materials/upload-by-topic")
async def upload_material_by_topic(
    course_id: str,
    background_tasks: BackgroundTasks,
    request: Request,
    topic_name: str = Form("General"),
    file: UploadFile = File(...),
    user: User = Depends(current_user),
):
    await require_course_teacher(course_id, user)
    topic_name = (topic_name or "").strip() or "General"
    # Find or create the topic
    topic = await Topic.find_one(Topic.course_id == course_id, Topic.title == topic_name)
    if not topic:
        topic = Topic(
            title=topic_name,
            description="Automatically created during upload",
            course_id=course_id,
            materials=[]
        )
        await topic.insert()

    if not hasattr(topic, 'materials') or topic.materials is None:
        topic.materials = []

    # Save file
    file_ext = os.path.splitext(file.filename or "")[1]
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    upload_path = UPLOAD_DIR / unique_filename
    
    with open(upload_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Detect the real file type (the extension may be wrong or missing) and convert images,
    # picture-only slides and old Office files to PDF. Scanned pages are read later, when indexing.
    try:
        upload_path = Path(await asyncio.to_thread(convert_file, str(upload_path)))
    except UnsupportedFile as e:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(e))
    unique_filename = upload_path.name
    await persist(upload_path)  # keep a copy in MongoDB (free hosts wipe their disks)
    file_url = f"{public_base_url(request, PUBLIC_API_BASE_URL)}/uploads/{unique_filename}"
    
    material = Material(title=file.filename or "Untitled file", url=file_url, type=upload_path.suffix.lstrip(".") or "file")
    topic.materials.append(material)
    await topic.save()

    background_tasks.add_task(
        index_material, course_id, str(topic.id), topic.title, material.title, file_url, str(upload_path)
    )
    return topic

@router.get("/{course_id}/topics")
async def get_course_topics(course_id: PydanticObjectId):
    topics = await Topic.find(Topic.course_id == str(course_id)).to_list()
    return topics


def _check_can_join(course: Course, user: User) -> None:
    if course_teacher_id(course) == str(user.id):
        raise HTTPException(status_code=400, detail="You teach this class, so you can't join it as a student.")
    if role_value(user) != "student":
        raise HTTPException(status_code=403, detail="Only student accounts can join classes. Sign up as a student to join one.")


@router.post("/join/{course_id}")
async def join_course(course_id: PydanticObjectId, payload: JoinCourseRequest, user: User = Depends(current_user)):
    course = await Course.get(course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    _check_can_join(course, user)
    existing = await Enrollment.find_one(
        Enrollment.course_id == str(course_id),
        Enrollment.student_id == str(user.id),
    )
    if existing:
        return {
            "message": "Already enrolled",
            "course_id": str(course_id),
            "student_id": str(user.id),
        }

    enrollment = Enrollment(course_id=str(course_id), student_id=str(user.id))
    await enrollment.insert()
    return {
        "message": "Joined course successfully",
        "course_id": str(course_id),
        "student_id": str(user.id),
    }


@router.post("/join-by-code")
async def join_course_by_code(payload: JoinByCodeRequest, user: User = Depends(current_user)):
    course = await Course.find_one(Course.join_code == payload.join_code.strip().upper())
    if not course:
        raise HTTPException(status_code=404, detail="Invalid join code. No classroom found.")
    _check_can_join(course, user)
    existing = await Enrollment.find_one(
        Enrollment.course_id == str(course.id),
        Enrollment.student_id == str(user.id),
    )
    if existing:
        return {
            "message": "Already enrolled",
            "course_id": str(course.id),
            "course_title": course.title,
        }

    enrollment = Enrollment(course_id=str(course.id), student_id=str(user.id))
    await enrollment.insert()
    return {
        "message": "Joined classroom successfully",
        "course_id": str(course.id),
        "course_title": course.title,
    }


@router.delete("/{course_id}/leave")
async def leave_course(course_id: PydanticObjectId, user: User = Depends(current_user)):
    """A student leaves a class. Their past submissions and scores stay with the teacher."""
    deleted = await Enrollment.find(
        {"course_id": str(course_id), "$or": [{"student_id": str(user.id)}, {"student_id": user.id}]}
    ).delete()
    if not deleted or not getattr(deleted, "deleted_count", 0):
        raise HTTPException(status_code=404, detail="You are not a student in this class.")
    return {"message": "You left the class"}


@router.get("/created-by/{user_id}")
async def get_created_courses(user_id: PydanticObjectId):
    user = await _get_user(user_id)
    courses = await Course.find(Course.teacher.id == user.id).to_list()
    return [_serialize_course(c) for c in courses]



# (Moved above /{course_id} to fix route matching order — kept here as reference)


@router.delete("/{course_id}")
async def delete_course(course_id: PydanticObjectId, user: User = Depends(current_user)):
    course = await require_course_teacher(course_id, user)

    # Delete all topics belonging to this course
    await Topic.find(Topic.course_id == str(course_id)).delete()
    # Delete all enrollments for this course
    await Enrollment.find(Enrollment.course_id == str(course_id)).delete()
    await delete_course_chunks(str(course_id))
    await course.delete()
    return {"message": "Course deleted successfully"}


@router.delete("/{course_id}/topics/{topic_id}")
async def delete_topic(course_id: PydanticObjectId, topic_id: PydanticObjectId, user: User = Depends(current_user)):
    await require_course_teacher(course_id, user)
    topic = await Topic.get(topic_id)
    if not topic or topic.course_id != str(course_id):
        raise HTTPException(status_code=404, detail="Topic not found")
    await delete_course_chunks(str(course_id), topic_id=str(topic_id))
    await topic.delete()
    return {"message": "Topic deleted successfully"}


@router.put("/{course_id}/topics/{topic_id}")
async def update_topic(course_id: PydanticObjectId, topic_id: PydanticObjectId, topic_data: TopicCreate, user: User = Depends(current_user)):
    await require_course_teacher(course_id, user)
    topic = await Topic.get(topic_id)
    if not topic or topic.course_id != str(course_id):
        raise HTTPException(status_code=404, detail="Topic not found")
    
    topic.title = topic_data.title
    topic.description = topic_data.description
    await topic.save()
    return topic


@router.delete("/{course_id}/topics/{topic_id}/materials/{material_index}")
async def delete_material(course_id: PydanticObjectId, topic_id: PydanticObjectId, material_index: int, user: User = Depends(current_user)):
    await require_course_teacher(course_id, user)
    topic = await Topic.get(topic_id)
    if not topic or topic.course_id != str(course_id):
        raise HTTPException(status_code=404, detail="Topic not found")
    
    if not topic.materials or material_index >= len(topic.materials):
        raise HTTPException(status_code=404, detail="Material not found")
    
    deleted = topic.materials.pop(material_index)
    await topic.save()
    await delete_material_chunks(str(course_id), deleted.url)
    return {"message": f"Material '{deleted.title}' deleted", "topic": topic}



@router.post("/{course_id}/reindex")
async def reindex_course(course_id: str, user: User = Depends(current_user)):
    """Rebuild the RAG index for every uploaded file in a course (e.g. files added before RAG existed)."""
    await require_course_teacher(course_id, user)
    topics = await Topic.find(Topic.course_id == course_id).to_list()
    await delete_course_chunks(course_id)
    indexed, skipped = [], []
    for topic in topics:
        for m in topic.materials or []:
            path = await local_path_for_url(m.url)
            if not path:
                skipped.append(m.title)
                continue
            count = await index_material(course_id, str(topic.id), topic.title, m.title, m.url, str(path))
            indexed.append({"title": m.title, "chunks": count})
    return {"indexed": indexed, "skipped_links": skipped}


@router.get("/{course_id}/index-status")
async def index_status(course_id: str):
    """How much of the course the tutor can search."""
    chunks = await DocChunk.find(DocChunk.course_id == course_id).to_list()
    by_material: dict[str, int] = {}
    for c in chunks:
        by_material[c.material_title] = by_material.get(c.material_title, 0) + 1
    return {
        "chunks": len(chunks),
        "with_embeddings": sum(1 for c in chunks if c.embedding),
        "materials": by_material,
    }
