"""Who may do what.

Every request from the web app carries the signed-in user's id in the X-User-Id header.
Accounts are either teachers (create classes, post material, set quizzes and assignments,
grade) or students (join classes with a code, take quizzes, submit work). Inside a class,
only the teacher who created it can change it.
"""
from typing import Optional

from beanie import PydanticObjectId
from fastapi import Header, HTTPException, Request

from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole

TEACHER_ROLES = {UserRole.TEACHER, UserRole.ADMIN}


def link_id(value) -> str:
    """The id behind a Beanie Link, a fetched document or a raw ObjectId."""
    if value is None:
        return ""
    if isinstance(value, (PydanticObjectId, str)):
        return str(value)
    if getattr(value, "id", None) is not None:
        return str(value.id)
    ref = getattr(value, "ref", None)
    if ref is not None and getattr(ref, "id", None) is not None:
        return str(ref.id)
    return ""


def course_teacher_id(course: Course) -> str:
    return link_id(getattr(course, "teacher", None))


def role_value(user: User) -> str:
    role = user.role
    return role.value if hasattr(role, "value") else str(role)


def is_teacher_account(user: User) -> bool:
    return user.role in TEACHER_ROLES


async def optional_user(x_user_id: Optional[str] = Header(None)) -> Optional[User]:
    if not x_user_id:
        return None
    try:
        return await User.get(PydanticObjectId(x_user_id))
    except Exception:
        return None


async def current_user(x_user_id: Optional[str] = Header(None)) -> User:
    user = await optional_user(x_user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Please sign in again.")
    return user


async def get_course_or_404(course_id) -> Course:
    try:
        course = await Course.get(PydanticObjectId(str(course_id)))
    except Exception:
        course = None
    if not course:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return course


def is_course_teacher(course: Course, user: Optional[User]) -> bool:
    if user is None:
        return False
    return course_teacher_id(course) == str(user.id)


async def is_enrolled(course_id: str, user_id: str) -> bool:
    record = await Enrollment.find_one(
        {"course_id": str(course_id), "$or": [{"student_id": str(user_id)}, {"student_id": PydanticObjectId(str(user_id))}]}
    )
    return record is not None


async def course_role(course: Course, user: Optional[User]) -> str:
    """'teacher', 'student' or 'none' for this user in this class."""
    if user is None:
        return "none"
    if is_course_teacher(course, user):
        return "teacher"
    if await is_enrolled(str(course.id), str(user.id)):
        return "student"
    return "none"


async def require_course_teacher(course_id, user: User) -> Course:
    course = await get_course_or_404(course_id)
    if not is_course_teacher(course, user):
        raise HTTPException(status_code=403, detail="Only the teacher of this class can do that.")
    return course


async def require_course_member(course_id, user: User) -> Course:
    course = await get_course_or_404(course_id)
    if await course_role(course, user) == "none":
        raise HTTPException(status_code=403, detail="You are not a member of this class.")
    return course


def public_base_url(request: Request, configured: str = "") -> str:
    """Base URL that browsers can reach for /uploads links.

    PUBLIC_API_BASE_URL wins when it is set to a real host. Otherwise use the address the
    request came in on (Render puts the real https scheme in X-Forwarded-Proto)."""
    configured = (configured or "").strip().rstrip("/")
    if configured and "127.0.0.1" not in configured and "localhost" not in configured:
        return configured
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    if host and "127.0.0.1" not in host and "localhost" not in host:
        return f"{proto.split(',')[0].strip()}://{host}"
    return configured or str(request.base_url).rstrip("/")
