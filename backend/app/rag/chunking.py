"""Split documents into overlapping, page-aware chunks."""
import re
from dataclasses import dataclass, field


@dataclass
class Chunk:
    text: str
    page: int | None = None
    chunk_index: int = 0
    metadata: dict = field(default_factory=dict)


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def chunk_pages(
    pages: list[tuple[int | None, str]],
    chunk_words: int = 180,
    overlap_words: int = 40,
    min_words: int = 12,
) -> list[Chunk]:
    """Chunk a document given as [(page_number, page_text), ...].

    Chunks never cross a page boundary, so every chunk can be cited with a page number.
    Very short fragments (headers, page numbers) are dropped.
    """
    if overlap_words >= chunk_words:
        raise ValueError("overlap_words must be smaller than chunk_words")

    chunks: list[Chunk] = []
    step = chunk_words - overlap_words
    for page, raw in pages:
        words = normalize_whitespace(raw).split(" ")
        words = [w for w in words if w]
        if len(words) < min_words:
            continue
        start = 0
        while start < len(words):
            window = words[start : start + chunk_words]
            if len(window) >= min_words:
                chunks.append(Chunk(text=" ".join(window), page=page, chunk_index=len(chunks)))
            if start + chunk_words >= len(words):
                break
            start += step
    return chunks


def chunk_text(text: str, **kwargs) -> list[Chunk]:
    """Chunk plain text that has no page information."""
    return chunk_pages([(None, text)], **kwargs)
