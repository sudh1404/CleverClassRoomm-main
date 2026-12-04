"""Study tools for one uploaded document: summary and flashcards as validated JSON."""
import asyncio
import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.llm_client import generate
from app.schemas.llm_outputs import DocSummaryOut, FlashcardsOut, parse_json_reply
from app.utils.file_utils import extract_pages

T = TypeVar("T", bound=BaseModel)
MAX_DOC_CHARS = 150_000  # generous: flash models read long inputs well


def has_pages(file_path: str) -> bool:
    """True for paged documents (PDFs, slides, sheets, EPUB chapters); False for Word, web and text files."""
    return any(page is not None for page, _ in extract_pages(file_path))


def document_text(file_path: str, max_chars: int = MAX_DOC_CHARS) -> str:
    """The document's text with [Page n] markers, so outputs can point back to pages."""
    parts, total = [], 0
    for page, text in extract_pages(file_path):
        block = f"[Page {page}]\n{text.strip()}" if page else text.strip()
        if total + len(block) > max_chars:
            parts.append(block[: max_chars - total])
            break
        parts.append(block)
        total += len(block)
    return "\n\n".join(p for p in parts if p)


async def generate_structured(prompt: str, schema: type[T], retries: int = 1) -> T:
    """Ask for JSON, validate it, and on failure retry once with the validation errors."""
    attempt_prompt = prompt
    last_error: Exception | None = None
    for _ in range(retries + 1):
        reply = await generate(attempt_prompt, json_mode=True, temperature=0.3)
        try:
            return schema.model_validate(parse_json_reply(reply))
        except (ValidationError, json.JSONDecodeError) as e:
            last_error = e
            attempt_prompt = (
                f"{prompt}\n\nYour previous reply was invalid:\n{str(e)[:1500]}\n"
                "Return corrected JSON that matches the schema exactly."
            )
    raise ValueError(f"Model output failed validation: {last_error}")


SUMMARY_PROMPT = """You are an expert study assistant. Summarise the document below for a student revising it.

Return ONLY JSON with this schema:
{{
  "title": "a short, clear title for the document",
  "overview": "2-3 sentences on what the document covers and why it matters",
  "sections": [
    {{"heading": "a main topic, in the document's order", "points": ["3-6 concise key points"], "pages": [page numbers where it is covered]}}
  ],
  "key_terms": [{{"term": "...", "definition": "one sentence"}}]
}}

Rules: 4-10 sections that follow the document's structure; only facts from the document; up to 12 key terms;
page numbers come only from the [Page n] markers. If the document has no [Page n] markers, use an empty list for "pages".

Document:
{text}
"""

FLASHCARD_PROMPT = """You are an expert study assistant. Write {count} flashcards that test the most important ideas in the document below.

Return ONLY JSON: {{"cards": [{{"front": "a question or term", "back": "a concise answer (1-3 sentences)", "page": page number or null}}]}}

Rules: cover the whole document, not just the start; mix definitions, explanations and applications;
no duplicate cards; only facts from the document; page numbers come only from the [Page n] markers
(use null when the document has none).

Document:
{text}
"""


async def summarize_document(file_path: str) -> dict:
    text = await asyncio.to_thread(document_text, file_path)
    if not text.strip():
        raise ValueError("This file has no readable text (it may be a scanned PDF).")
    summary = (await generate_structured(SUMMARY_PROMPT.format(text=text), DocSummaryOut)).model_dump()
    # Never show page references the document doesn't have (models sometimes invent them).
    paged = await asyncio.to_thread(has_pages, file_path)
    page_count = text.count("[Page ")
    for section in summary["sections"]:
        section["pages"] = [p for p in section["pages"] if paged and 1 <= p <= max(page_count, 1)]
    return summary


async def make_flashcards(file_path: str, count: int = 12) -> list[dict]:
    text = await asyncio.to_thread(document_text, file_path)
    if not text.strip():
        raise ValueError("This file has no readable text (it may be a scanned PDF).")
    out = await generate_structured(FLASHCARD_PROMPT.format(text=text, count=count), FlashcardsOut)
    paged = await asyncio.to_thread(has_pages, file_path)
    seen, cards = set(), []
    for card in out.cards:
        if not paged:
            card.page = None
        key = card.front.strip().lower()
        if key not in seen:
            seen.add(key)
            cards.append(card.model_dump())
    return cards
