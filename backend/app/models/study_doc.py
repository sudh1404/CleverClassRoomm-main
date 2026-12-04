from datetime import datetime
from typing import Optional

from beanie import Document, Indexed
from pydantic import BaseModel, Field


class StudyMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str
    sources: list[dict] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)


class StudyDoc(Document):
    """A document a student uploaded to study on its own: chat, summary, flashcards, quiz."""

    user_id: Indexed(str)
    title: str
    filename: str
    url: str
    file_path: str
    source_link: Optional[str] = None  # set when the document was imported from a link
    status: str = "ready"  # "processing" while it is being read and indexed, then "ready" or "failed"
    error: Optional[str] = None
    page_count: int = 0
    chunk_count: int = 0
    summary: Optional[dict] = None
    flashcards: Optional[list[dict]] = None
    messages: list[StudyMessage] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "study_docs"

    @property
    def index_key(self) -> str:
        """Namespace for this document's chunks in the shared doc_chunks collection."""
        return f"doc:{self.id}"
