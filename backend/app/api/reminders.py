"""Reminders: what needs attention soon, across a user's classes.

Students see work that is due or overdue, quizzes they haven't taken, and dates coming up.
Teachers see submissions waiting to be graded, deadlines coming up and dates coming up.
"""
from datetime import datetime, timedelta
from typing import List, Optional

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.access import course_role, course_teacher_id, current_user, get_course_or_404, link_id
from app.models.assignment import Assignment, Submission, SubmissionStatus
from app.models.calendar_event import CalendarEvent, EventVisibility
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.quiz import Quiz, QuizResult
from app.models.user import User

router = APIRouter()

DUE_AHEAD = timedelta(days=14)   # assignments due within this window
EVENTS_AHEAD = timedelta(days=7)  # calendar dates within this window
OVERDUE_BACK = timedelta(days=7)  # still remind about work this late


class Reminder(BaseModel):
    kind: str  # "assignment", "quiz", "grading", "event"
    id: str
    title: str
    course_id: str = ""
    course_name: str = ""
    due: Optional[datetime] = None
    status: str  # "overdue", "due", "todo", "to_grade", "upcoming"
    detail: str = ""
    link: str = ""


_ORDER = {"overdue": 0, "to_grade": 1, "due": 2, "upcoming": 3, "todo": 4}


def _sort(items: List[Reminder]) -> List[Reminder]:
    far = datetime.max
    return sorted(items, key=lambda r: (_ORDER.get(r.status, 9), r.due or far))


async def _for_course(course: Course, user: User, role: str, now: datetime) -> List[Reminder]:
    cid = str(course.id)
    base = f"/dashboard/courses/{cid}"
    items: List[Reminder] = []

    assignments = await Assignment.find(
        {"$or": [{"course.$id": course.id}, {"course": course.id}]}
    ).to_list()

    if role == "student":
        mine = await Submission.find({"student.$id": user.id}).to_list()
        submitted = {link_id(s.assignment) for s in mine}
        for a in assignments:
            if str(a.id) in submitted or not a.due_date:
                continue
            if now - OVERDUE_BACK <= a.due_date < now:
                items.append(Reminder(kind="assignment", id=str(a.id), title=a.title, course_id=cid, course_name=course.title,
                                      due=a.due_date, status="overdue", detail="Overdue, not submitted", link=f"{base}/assignments"))
            elif now <= a.due_date <= now + DUE_AHEAD:
                items.append(Reminder(kind="assignment", id=str(a.id), title=a.title, course_id=cid, course_name=course.title,
                                      due=a.due_date, status="due", detail="Not submitted yet", link=f"{base}/assignments"))

        teacher_id = course_teacher_id(course)
        quizzes = await Quiz.find({"course.$id": course.id}).to_list()
        class_quizzes = [q for q in quizzes if q.creator_id is None or q.creator_id == teacher_id]
        if class_quizzes:
            taken = {str(r.quiz_id) for r in await QuizResult.find({"student_id": user.id}).to_list()}
            for q in class_quizzes:
                if str(q.id) not in taken:
                    items.append(Reminder(kind="quiz", id=str(q.id), title=q.title, course_id=cid, course_name=course.title,
                                          status="todo", detail=f"Quiz not taken · {len(q.questions)} questions", link=f"{base}/quizzes"))
    elif role == "teacher":
        students = await Enrollment.find({"course_id": cid}).count()
        for a in assignments:
            subs = await Submission.find({"assignment.$id": a.id}).to_list()
            waiting = sum(1 for s in subs if s.status == SubmissionStatus.PENDING)
            if waiting:
                items.append(Reminder(kind="grading", id=str(a.id), title=a.title, course_id=cid, course_name=course.title,
                                      due=a.due_date, status="to_grade",
                                      detail=f"{waiting} submission{'s' if waiting != 1 else ''} to grade", link=f"{base}/assignments"))
            if a.due_date and now <= a.due_date <= now + DUE_AHEAD:
                items.append(Reminder(kind="assignment", id=f"{a.id}-due", title=a.title, course_id=cid, course_name=course.title,
                                      due=a.due_date, status="due", detail=f"{len(subs)} of {students} submitted",
                                      link=f"{base}/assignments"))

    events = await CalendarEvent.find(
        {
            "date": {"$gte": now - timedelta(hours=12), "$lte": now + EVENTS_AHEAD},
            "$or": [
                {"visibility": {"$ne": EventVisibility.PERSONAL.value}, "course_id": cid},
                {"visibility": EventVisibility.PERSONAL.value, "creator_id": str(user.id), "course_id": cid},
            ],
        }
    ).to_list()
    for ev in events:
        personal = ev.visibility == EventVisibility.PERSONAL
        kind = ev.event_type.value if hasattr(ev.event_type, "value") else str(ev.event_type)
        items.append(Reminder(kind="event", id=str(ev.id), title=ev.title, course_id=cid, course_name=course.title, due=ev.date,
                              status="upcoming", detail=("Your reminder" if personal else kind.capitalize()), link=f"{base}/calendar"))
    return items


async def _personal_without_class(user: User, now: datetime) -> List[Reminder]:
    events = await CalendarEvent.find(
        {
            "visibility": EventVisibility.PERSONAL.value,
            "creator_id": str(user.id),
            "course_id": "",
            "date": {"$gte": now - timedelta(hours=12), "$lte": now + EVENTS_AHEAD},
        }
    ).to_list()
    return [
        Reminder(kind="event", id=str(ev.id), title=ev.title, due=ev.date, status="upcoming",
                 detail="Your reminder", link="/dashboard/calendar")
        for ev in events
    ]


@router.get("/", response_model=List[Reminder])
async def get_reminders(course_id: Optional[str] = None, user: User = Depends(current_user)):
    """Reminders for one class (course_id) or for every class the user is in."""
    now = datetime.utcnow()
    if course_id:
        course = await get_course_or_404(course_id)
        role = await course_role(course, user)
        if role == "none":
            raise HTTPException(status_code=403, detail="You are not a member of this class.")
        return _sort(await _for_course(course, user, role, now))

    items: List[Reminder] = []
    taught = await Course.find({"$or": [{"teacher.$id": user.id}, {"teacher.id": user.id}]}).to_list()
    for c in taught:
        items += await _for_course(c, user, "teacher", now)
    seen = {str(c.id) for c in taught}
    for e in await Enrollment.find({"$or": [{"student_id": str(user.id)}, {"student_id": user.id}]}).to_list():
        if str(e.course_id) in seen:
            continue
        seen.add(str(e.course_id))
        try:
            c = await Course.get(PydanticObjectId(str(e.course_id)))
        except Exception:
            c = None
        if c:
            items += await _for_course(c, user, "student", now)
    items += await _personal_without_class(user, now)
    return _sort(items)
