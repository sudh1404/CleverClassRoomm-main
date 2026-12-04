"""Index course materials into MongoDB and search them.

Chunks and their embeddings are stored in the `doc_chunks` collection. Search loads a
course's chunks and ranks them in memory, which is fast at classroom scale (thousands of
chunks). For much larger corpora, the same documents can move to MongoDB Atlas Vector Search.
"""
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

from beanie import Document, Indexed
from pydantic import Field

from app.utils.file_utils import extract_pages
from app.utils.ocr import OcrError, ensure_ocr
from app.storage import UPLOAD_DIR, ensure_local, persist

from .chunking import Chunk, chunk_pages
from .embeddings import get_embedder
from .retriever import Candidate, Hit, hybrid_search

BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIRS = [BACKEND_DIR / "uploads", BACKEND_DIR.parent / "uploads"]


class DocChunk(Document):
    course_id: Indexed(str)
    topic_id: Optional[str] = None
    topic_title: str = ""
    material_title: str = ""
    source_url: Indexed(str) = ""
    page: Optional[int] = None
    chunk_index: int = 0
    text: str
    embedding: Optional[list[float]] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "doc_chunks"


async def local_path_for_url(url: str) -> Optional[Path]:
    """Map a stored material URL like http://host/uploads/<file> to the file on disk
    (restored from MongoDB if needed)."""
    if "/uploads/" not in (url or ""):
        return None
    return await ensure_local(url.split("/uploads/", 1)[1])


async def embed_chunks(chunks: list[Chunk]) -> list[Optional[list[float]]]:
    embedder = get_embedder()
    if not embedder or not chunks:
        return [None] * len(chunks)
    try:
        return await embedder.embed_documents([c.text for c in chunks])
    except Exception as e:  # keep indexing even if embeddings fail; BM25 still works
        print(f"[RAG] Embedding failed, storing chunks without vectors: {e}")
        return [None] * len(chunks)


async def index_material(
    course_id: str,
    topic_id: Optional[str],
    topic_title: str,
    material_title: str,
    source_url: str,
    file_path: str,
) -> int:
    """(Re)index one material file. Returns the number of chunks stored."""
    await DocChunk.find(DocChunk.course_id == course_id, DocChunk.source_url == source_url).delete()
    try:
        await ensure_ocr(file_path)  # read scanned pages first, if there are any
    except OcrError as e:
        print(f"[RAG] {e} Indexing the selectable text only.")
    # PDF parsing is CPU work; run it in a thread so the server keeps answering other requests.
    chunks = await asyncio.to_thread(lambda: chunk_pages(extract_pages(file_path)))
    if Path(file_path).parent == UPLOAD_DIR:
        await persist(file_path)  # keep the OCR text too, so scans aren't re-read after a restart
    vectors = await embed_chunks(chunks)
    docs = [
        DocChunk(
            course_id=course_id,
            topic_id=topic_id,
            topic_title=topic_title,
            material_title=material_title,
            source_url=source_url,
            page=c.page,
            chunk_index=c.chunk_index,
            text=c.text,
            embedding=v,
        )
        for c, v in zip(chunks, vectors)
    ]
    if docs:
        await DocChunk.insert_many(docs)
    print(f"[RAG] Indexed {len(docs)} chunks from '{material_title}'")
    return len(docs)


async def delete_material_chunks(course_id: str, source_url: str) -> None:
    await DocChunk.find(DocChunk.course_id == course_id, DocChunk.source_url == source_url).delete()


async def delete_course_chunks(course_id: str, topic_id: Optional[str] = None) -> None:
    query = {"course_id": course_id}
    if topic_id:
        query["topic_id"] = topic_id
    await DocChunk.find(query).delete()


def _to_candidate(doc: DocChunk) -> Candidate:
    return Candidate(
        text=doc.text,
        embedding=doc.embedding,
        metadata={
            "topic": doc.topic_title,
            "title": doc.material_title,
            "url": doc.source_url,
            "type": "pdf",
            "page": doc.page,
        },
    )


def candidates_from_chunks(chunks: list[Chunk], metadata: dict, vectors=None) -> list[Candidate]:
    vectors = vectors or [None] * len(chunks)
    return [
        Candidate(text=c.text, embedding=v, metadata={**metadata, "page": c.page})
        for c, v in zip(chunks, vectors)
    ]


async def search(
    query: str,
    course_id: Optional[str] = None,
    extra_candidates: Optional[list[Candidate]] = None,
    k: int = 5,
) -> list[Hit]:
    """Search a course's indexed materials, plus any extra candidates (e.g. an uploaded file)."""
    candidates: list[Candidate] = []
    if course_id:
        docs = await DocChunk.find(DocChunk.course_id == course_id).to_list()
        candidates.extend(_to_candidate(d) for d in docs)
    if extra_candidates:
        candidates.extend(extra_candidates)
    if not candidates:
        return []

    query_vec = None
    embedder = get_embedder()
    if embedder and any(c.embedding for c in candidates):
        try:
            query_vec = await embedder.embed_query(query)
        except Exception as e:
            print(f"[RAG] Query embedding failed, falling back to BM25 only: {e}")
    return hybrid_search(query, candidates, query_vec=query_vec, k=k)


def format_context(hits: list[Hit], max_chars_per_chunk: int = 1200) -> str:
    """Number the retrieved passages so the model can cite them as [1], [2], ..."""
    if not hits:
        return "No relevant course material was found."
    blocks = []
    for i, hit in enumerate(hits, start=1):
        m = hit.candidate.metadata
        where = " > ".join(p for p in [m.get("topic"), m.get("title")] if p)
        page = f", page {m['page']}" if m.get("page") else ""
        blocks.append(f"[{i}] ({where}{page})\n{hit.candidate.text[:max_chars_per_chunk]}")
    return "\n\n".join(blocks)


def hits_to_sources(hits: list[Hit]) -> list[dict]:
    sources = []
    for i, hit in enumerate(hits, start=1):
        m = hit.candidate.metadata
        sources.append(
            {
                "citation": i,
                "topic": m.get("topic", ""),
                "title": m.get("title", ""),
                "url": m.get("url", ""),
                "type": m.get("type", "pdf"),
                "page": m.get("page"),
                "snippet": hit.candidate.text[:220],
                "score": hit.score,
            }
        )
    return sources
