"""Calendar: class events, personal events and assignment deadlines.

- Class events are added by the class teacher and everyone in the class sees them.
- Personal events are private reminders: only the person who added them sees them.
  Students can only add personal events; teachers can add either.
"""
from datetime import datetime
from typing import List, Literal, Optional

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.access import (
    course_role,
    course_teacher_id,
    current_user,
    get_course_or_404,
    link_id,
    require_course_teacher,
)
from app.models.assignment import Assignment
from app.models.calendar_event import CalendarEvent, EventType, EventVisibility
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.user import User

router = APIRouter()


class EventCreateRequest(BaseModel):
    title: str
    description: Optional[str] = None
    date: datetime
    event_type: EventType = EventType.GENERAL
    course_id: Optional[str] = None
    visibility: Literal["class", "personal"] = "personal"


class CalendarResponse(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    date: datetime
    type: str  # 'exam', 'submission', 'holiday', 'general', 'assignment_deadline'
    course_name: str
    course_id: str
    visibility: str = "class"  # 'class', 'personal' or 'deadline'
    can_delete: bool = False


async def _user_course_ids(user: User) -> List[str]:
    """Every class the user teaches or has joined."""
    taught = await Course.find({"$or": [{"teacher.$id": user.id}, {"teacher.id": user.id}]}).to_list()
    ids = [str(c.id) for c in taught]
    enrollments = await Enrollment.find(
        {"$or": [{"student_id": str(user.id)}, {"student_id": user.id}]}
    ).to_list()
    for e in enrollments:
        if str(e.course_id) not in ids:
            ids.append(str(e.course_id))
    return ids


@router.get("/", response_model=List[CalendarResponse])
async def get_calendar(course_id: Optional[str] = None, user: User = Depends(current_user), user_id: Optional[str] = None):
    """Events this user can see: class events and deadlines for their classes, plus their own
    personal events. With course_id, only that class (and personal events tied to it)."""
    uid = str(user.id)
    if course_id:
        course = await get_course_or_404(course_id)
        if await course_role(course, user) == "none":
            raise HTTPException(status_code=403, detail="You are not a member of this class.")
        course_ids = [str(course.id)]
    else:
        course_ids = await _user_course_ids(user)

    titles: dict[str, str] = {}
    teachers: dict[str, str] = {}
    for cid in course_ids:
        try:
            c = await Course.get(PydanticObjectId(cid))
        except Exception:
            c = None
        if c:
            titles[cid] = c.title
            teachers[cid] = course_teacher_id(c)

    personal_filter = {"visibility": EventVisibility.PERSONAL.value, "creator_id": uid}
    if course_id:
        personal_filter["course_id"] = str(course_id)
    object_ids = []
    for cid in course_ids:
        try:
            object_ids.append(PydanticObjectId(cid))
        except Exception:
            pass
    not_personal = {"visibility": {"$ne": EventVisibility.PERSONAL.value}}
    query = {
        "$or": [
            {**not_personal, "course_id": {"$in": course_ids}},
            {**not_personal, "course.$id": {"$in": object_ids}},  # older events stored only the link
            personal_filter,
        ]
    }
    events: List[CalendarResponse] = []
    for ev in await CalendarEvent.find(query).to_list():
        cid = ev.course_id or link_id(ev.course)
        personal = ev.visibility == EventVisibility.PERSONAL
        events.append(
            CalendarResponse(
                id=str(ev.id),
                title=ev.title,
                description=ev.description,
                date=ev.date,
                type=ev.event_type.value if hasattr(ev.event_type, "value") else str(ev.event_type),
                course_name=titles.get(cid, "Personal" if personal else ""),
                course_id=cid,
                visibility="personal" if personal else "class",
                can_delete=ev.creator_id == uid or (not personal and teachers.get(cid) == uid),
            )
        )

    if object_ids:
        assignments = await Assignment.find(
            {"$or": [{"course.$id": {"$in": object_ids}}, {"course": {"$in": object_ids}}]}
        ).to_list()
        for a in assignments:
            cid = link_id(a.course)
            events.append(
                CalendarResponse(
                    id=str(a.id),
                    title=f"Due: {a.title}",
                    description=a.description,
                    date=a.due_date,
                    type="assignment_deadline",
                    course_name=titles.get(cid, ""),
                    course_id=cid,
                    visibility="deadline",
                    can_delete=False,
                )
            )

    events.sort(key=lambda e: e.date)
    return events


@router.post("/")
async def create_event(req: EventCreateRequest, user: User = Depends(current_user), creator_id: Optional[str] = None):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="Give the event a title.")
    course = None
    if req.visibility == "class":
        if not req.course_id:
            raise HTTPException(status_code=400, detail="Pick the class this event is for.")
        course = await require_course_teacher(req.course_id, user)
    elif req.course_id:
        course = await get_course_or_404(req.course_id)
        if await course_role(course, user) == "none":
            raise HTTPException(status_code=403, detail="You are not a member of this class.")

    event = CalendarEvent(
        title=req.title.strip(),
        description=(req.description or "").strip() or None,
        date=req.date,
        event_type=req.event_type,
        course=course,
        course_id=str(course.id) if course else "",
        creator_id=str(user.id),
        visibility=EventVisibility(req.visibility),
    )
    await event.insert()
    return {"message": "Event created", "id": str(event.id), "visibility": req.visibility}


@router.delete("/{event_id}")
async def delete_event(event_id: str, user: User = Depends(current_user), teacher_id: Optional[str] = None):
    try:
        event = await CalendarEvent.get(PydanticObjectId(event_id))
    except Exception:
        event = None
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    allowed = event.creator_id == str(user.id)
    if not allowed and event.visibility != EventVisibility.PERSONAL and event.course_id:
        try:
            course = await get_course_or_404(event.course_id)
            allowed = course_teacher_id(course) == str(user.id)
        except HTTPException:
            allowed = False
    if not allowed:
        raise HTTPException(status_code=403, detail="You can only delete events you added.")
    await event.delete()
    return {"message": "Event deleted"}
