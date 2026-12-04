from datetime import datetime
from enum import Enum
from typing import Optional
from beanie import Document, Link
from .course import Course

class EventType(str, Enum):
    EXAM = "exam"
    SUBMISSION = "submission"
    HOLIDAY = "holiday"
    GENERAL = "general"


class EventVisibility(str, Enum):
    CLASS = "class"        # set by the teacher: everyone in the class sees it
    PERSONAL = "personal"  # only the person who added it sees it


class CalendarEvent(Document):
    title: str
    description: Optional[str] = None
    date: datetime
    event_type: EventType = EventType.GENERAL
    course: Optional[Link[Course]] = None  # personal events don't need a class
    course_id: str = ""  # Plain string copy for reliable querying
    creator_id: str  # User ID of whoever added it
    visibility: EventVisibility = EventVisibility.CLASS  # events made before this field were class events

    class Settings:
        name = "calendar_events"
