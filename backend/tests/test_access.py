"""Teacher and student permissions, checked without a database."""
import asyncio
from types import SimpleNamespace

import pytest
from beanie import PydanticObjectId
from fastapi import HTTPException
from starlette.requests import Request

from app.api import access, calendar, courses, quizzes
from app.models.user import UserRole

TEACHER = SimpleNamespace(id=PydanticObjectId(), role=UserRole.TEACHER, name="Ms T", email="t@x.com")
STUDENT = SimpleNamespace(id=PydanticObjectId(), role=UserRole.STUDENT, name="Sam", email="s@x.com")
OUTSIDER = SimpleNamespace(id=PydanticObjectId(), role=UserRole.STUDENT, name="Out", email="o@x.com")
COURSE = SimpleNamespace(id=PydanticObjectId(), teacher=TEACHER.id, title="Economics 101", join_code="ABC123")


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    async def get_course(_id, *a, **k):
        return COURSE if str(_id) == str(COURSE.id) else None

    async def find_enrollment(query, *a, **k):
        ids = [str(x.get("student_id")) for x in query.get("$or", [])]
        return object() if str(STUDENT.id) in ids and query.get("course_id") == str(COURSE.id) else None

    monkeypatch.setattr(access.Course, "get", get_course)
    monkeypatch.setattr(access.Enrollment, "find_one", find_enrollment)


def _request(headers: dict, scheme="http", host="10.0.0.5:10000") -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in {"host": host, **headers}.items()]
    return Request({"type": "http", "scheme": scheme, "server": ("10.0.0.5", 10000), "path": "/", "headers": raw})


def test_course_roles():
    assert run(access.course_role(COURSE, TEACHER)) == "teacher"
    assert run(access.course_role(COURSE, STUDENT)) == "student"
    assert run(access.course_role(COURSE, OUTSIDER)) == "none"
    assert run(access.course_role(COURSE, None)) == "none"


def test_only_the_class_teacher_passes():
    assert run(access.require_course_teacher(COURSE.id, TEACHER)) is COURSE
    for user in (STUDENT, OUTSIDER):
        with pytest.raises(HTTPException) as e:
            run(access.require_course_teacher(COURSE.id, user))
        assert e.value.status_code == 403


def test_a_teacher_of_another_class_is_not_this_class_teacher():
    other_teacher = SimpleNamespace(id=PydanticObjectId(), role=UserRole.TEACHER)
    with pytest.raises(HTTPException):
        run(access.require_course_teacher(COURSE.id, other_teacher))


def test_students_cannot_create_classes():
    with pytest.raises(HTTPException) as e:
        run(courses.create_course(courses.CourseCreate(title="x", description="y"), creator=STUDENT))
    assert e.value.status_code == 403


def test_join_rules():
    courses._check_can_join(COURSE, STUDENT)  # fine
    with pytest.raises(HTTPException) as e:
        courses._check_can_join(COURSE, TEACHER)
    assert e.value.status_code == 400
    other_teacher = SimpleNamespace(id=PydanticObjectId(), role=UserRole.TEACHER)
    with pytest.raises(HTTPException) as e:
        courses._check_can_join(COURSE, other_teacher)
    assert e.value.status_code == 403


def test_students_cannot_add_notes_or_topics():
    with pytest.raises(HTTPException) as e:
        run(courses.add_topic(COURSE.id, courses.TopicCreate(title="Unit 1"), user=STUDENT))
    assert e.value.status_code == 403


def test_students_cannot_make_quizzes():
    manual = quizzes.QuizCreate(
        title="Q", course_id=COURSE.id,
        questions=[quizzes.QuestionCreate(text="2+2?", options=["3", "4"], correct_option_index=1)],
    )
    with pytest.raises(HTTPException) as e:
        run(quizzes.create_quiz(manual, user=STUDENT))
    assert e.value.status_code == 403
    ai = quizzes.AIQuizGenerate(course_id=COURSE.id, topic="supply")
    with pytest.raises(HTTPException) as e:
        run(quizzes.ai_generate_quiz(ai, user=STUDENT))
    assert e.value.status_code == 403


def test_teacher_quiz_is_validated():
    bad = quizzes.QuizCreate(
        title="Q", course_id=COURSE.id,
        questions=[quizzes.QuestionCreate(text="2+2?", options=["4", "  "], correct_option_index=0)],
    )
    with pytest.raises(HTTPException) as e:
        run(quizzes.create_quiz(bad, user=TEACHER))
    assert e.value.status_code == 400


def test_students_do_not_get_answers_before_submitting():
    quiz = SimpleNamespace(
        id=PydanticObjectId(), title="Q", creator_id=str(TEACHER.id), created_at=None,
        questions=[SimpleNamespace(text="2+2?", options=["3", "4"], correct_option_index=1, explanation="maths")],
    )
    student_view = quizzes._quiz_out(quiz, with_answers=False, teacher_id=str(TEACHER.id))
    assert "correct_option_index" not in student_view["questions"][0]
    assert student_view["official"] is True
    teacher_view = quizzes._quiz_out(quiz, with_answers=True, teacher_id=str(TEACHER.id))
    assert teacher_view["questions"][0]["correct_option_index"] == 1


class _FakeEvent:
    saved = []

    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.id = PydanticObjectId()

    async def insert(self):
        _FakeEvent.saved.append(self)


def test_students_add_only_personal_events(monkeypatch):
    monkeypatch.setattr(calendar, "CalendarEvent", _FakeEvent)
    when = "2026-12-10T12:00:00"
    with pytest.raises(HTTPException) as e:
        run(calendar.create_event(
            calendar.EventCreateRequest(title="Exam", date=when, course_id=str(COURSE.id), visibility="class"), user=STUDENT))
    assert e.value.status_code == 403

    out = run(calendar.create_event(calendar.EventCreateRequest(title="Revise", date=when), user=STUDENT))
    assert out["visibility"] == "personal"
    assert _FakeEvent.saved[-1].creator_id == str(STUDENT.id)


def test_teacher_can_post_class_events(monkeypatch):
    monkeypatch.setattr(calendar, "CalendarEvent", _FakeEvent)
    req = calendar.EventCreateRequest(title="Midterm", date="2026-12-10T12:00:00", event_type="exam",
                                      course_id=str(COURSE.id), visibility="class")
    out = run(calendar.create_event(req, user=TEACHER))
    assert out["visibility"] == "class"
    assert _FakeEvent.saved[-1].course_id == str(COURSE.id)


def test_upload_links_use_the_public_address():
    # A real PUBLIC_API_BASE_URL always wins.
    assert access.public_base_url(_request({}), "https://api.example.com/") == "https://api.example.com"
    # Left at the localhost default on a host like Render: use the forwarded https address.
    req = _request({"x-forwarded-proto": "https"}, host="cleverclassroom-api.onrender.com")
    assert access.public_base_url(req, "http://127.0.0.1:8001") == "https://cleverclassroom-api.onrender.com"
    # Running locally: keep the local address.
    local = _request({}, host="127.0.0.1:8001")
    assert access.public_base_url(local, "http://127.0.0.1:8001") == "http://127.0.0.1:8001"
