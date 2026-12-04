"""Hybrid retrieval: BM25 keyword ranking + embedding similarity, fused with RRF.

Reciprocal Rank Fusion (RRF) combines rankings without having to calibrate BM25 scores
against cosine similarities: score(d) = sum over rankers of 1 / (k + rank(d)).
"""
from dataclasses import dataclass

import numpy as np

from .bm25 import BM25

RRF_K = 60


@dataclass
class Candidate:
    text: str
    metadata: dict
    embedding: list[float] | None = None


@dataclass
class Hit:
    candidate: Candidate
    score: float
    bm25_rank: int | None
    vector_rank: int | None


def _ranks(scores: list[float], positive_only: bool) -> dict[int, int]:
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    if positive_only:
        order = [i for i in order if scores[i] > 0]
    return {doc_idx: rank for rank, doc_idx in enumerate(order, start=1)}


def bm25_ranking(query: str, candidates: list[Candidate]) -> dict[int, int]:
    if not candidates:
        return {}
    return _ranks(BM25([c.text for c in candidates]).scores(query), positive_only=True)


def vector_ranking(query_vec: list[float] | None, candidates: list[Candidate]) -> dict[int, int]:
    idx = [i for i, c in enumerate(candidates) if c.embedding]
    if query_vec is None or not idx:
        return {}
    matrix = np.array([candidates[i].embedding for i in idx], dtype=np.float32)
    sims = matrix @ np.array(query_vec, dtype=np.float32)
    local = _ranks(sims.tolist(), positive_only=False)
    return {idx[local_i]: rank for local_i, rank in local.items()}


def hybrid_search(
    query: str,
    candidates: list[Candidate],
    query_vec: list[float] | None = None,
    k: int = 5,
    mode: str = "hybrid",
) -> list[Hit]:
    """Rank candidates for a query. mode is 'hybrid', 'bm25' or 'vector'."""
    bm25 = bm25_ranking(query, candidates) if mode in ("hybrid", "bm25") else {}
    vec = vector_ranking(query_vec, candidates) if mode in ("hybrid", "vector") else {}

    fused: dict[int, float] = {}
    for ranking in (bm25, vec):
        for doc_idx, rank in ranking.items():
            fused[doc_idx] = fused.get(doc_idx, 0.0) + 1.0 / (RRF_K + rank)

    top = sorted(fused.items(), key=lambda kv: kv[1], reverse=True)[:k]
    return [
        Hit(candidate=candidates[i], score=round(s, 5), bm25_rank=bm25.get(i), vector_rank=vec.get(i))
        for i, s in top
    ]
