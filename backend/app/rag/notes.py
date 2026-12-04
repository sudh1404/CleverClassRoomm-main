"""Pick passages from a class's uploaded notes to base a quiz on."""
from typing import Optional

from .retriever import Candidate, hybrid_search
from .embeddings import get_embedder


def spread(chunks: list, limit: int) -> list:
    """Up to `limit` chunks taken evenly from every file, in reading order, so a quiz
    covers the whole of the notes rather than just the first pages."""
    by_file: dict[str, list] = {}
    for c in chunks:
        by_file.setdefault(c.source_url or c.material_title, []).append(c)
    for items in by_file.values():
        items.sort(key=lambda c: ((c.page or 0), c.chunk_index))
    picked: list = []
    per_file = max(1, limit // max(1, len(by_file)))
    for items in by_file.values():
        if len(items) <= per_file:
            picked.extend(items)
        else:
            step = len(items) / per_file
            picked.extend(items[int(i * step)] for i in range(per_file))
    return picked[:limit]


def _format(chunks: list, max_chars: int) -> str:
    blocks, used = [], 0
    for i, c in enumerate(chunks, start=1):
        where = " > ".join(p for p in [c.topic_title, c.material_title] if p)
        page = f", page {c.page}" if c.page else ""
        text = c.text[:1500]
        if used + len(text) > max_chars:
            break
        used += len(text)
        blocks.append(f"[{i}] ({where}{page})\n{text}")
    return "\n\n".join(blocks)


async def notes_context(
    course_id: str,
    focus: str = "",
    topic_id: Optional[str] = None,
    source_url: Optional[str] = None,
    k: int = 10,
    max_chars: int = 12000,
) -> tuple[str, list[str]]:
    """Passages from the class notes (optionally one notes topic or one file).

    With a focus (e.g. "price elasticity") the most relevant passages are used; without one,
    passages are spread across all the selected notes. Returns the context and the file names."""
    from .store import DocChunk  # imported here so this module loads without a database

    query: dict = {"course_id": course_id}
    if topic_id:
        query["topic_id"] = topic_id
    if source_url:
        query["source_url"] = source_url
    chunks = await DocChunk.find(query).to_list()
    if not chunks:
        return "", []

    if focus.strip():
        candidates = [Candidate(text=c.text, embedding=c.embedding, metadata={"chunk": c}) for c in chunks]
        query_vec = None
        embedder = get_embedder()
        if embedder and any(c.embedding for c in chunks):
            try:
                query_vec = await embedder.embed_query(focus)
            except Exception as e:
                print(f"[Quiz] Query embedding failed, using keyword search only: {e}")
        hits = hybrid_search(focus, candidates, query_vec=query_vec, k=k)
        chosen = [h.candidate.metadata["chunk"] for h in hits]
        if len(chosen) < 3:  # the focus barely appears in the notes: widen to the whole selection
            chosen += [c for c in spread(chunks, k) if c not in chosen]
    else:
        chosen = spread(chunks, k)

    titles = list(dict.fromkeys(c.material_title for c in chosen if c.material_title))
    return _format(chosen[:k], max_chars), titles
