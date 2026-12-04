from app.rag.bm25 import BM25, tokenize
from app.rag.retriever import Candidate, hybrid_search
from app.rag.store import format_context, hits_to_sources

DOCS = [
    "A binary search tree keeps keys in sorted order so lookups take logarithmic time.",
    "Gradient descent updates model weights in the direction of the negative gradient.",
    "TCP uses a three-way handshake to establish a reliable connection between hosts.",
    "Normalization in relational databases removes redundancy using normal forms like 3NF.",
]


def cands(vectors=None):
    vectors = vectors or [None] * len(DOCS)
    return [Candidate(text=d, metadata={"title": f"doc{i}", "page": i + 1}, embedding=v) for i, (d, v) in enumerate(zip(DOCS, vectors))]


def test_tokenize_drops_stopwords_and_punctuation():
    assert tokenize("What is the TCP handshake?") == ["tcp", "handshake"]


def test_bm25_ranks_the_matching_document_first():
    scores = BM25(DOCS).scores("how does the tcp handshake work")
    assert max(range(len(DOCS)), key=lambda i: scores[i]) == 2


def test_bm25_only_mode_when_there_are_no_embeddings():
    hits = hybrid_search("database normal forms", cands(), query_vec=None, k=2)
    assert hits[0].candidate.metadata["title"] == "doc3"
    assert hits[0].vector_rank is None


def test_vector_search_finds_semantic_match_without_shared_words():
    # Fake 4-d embeddings: each document points along its own axis.
    vectors = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    query_vec = [0, 0.9, 0.1, 0]  # "how do neural nets learn?" shares no words with doc1
    hits = hybrid_search("how do neural nets learn", cands(vectors), query_vec=query_vec, k=1, mode="vector")
    assert hits[0].candidate.metadata["title"] == "doc1"


def test_hybrid_fuses_both_rankings():
    vectors = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    hits = hybrid_search("tcp handshake", cands(vectors), query_vec=[0, 0, 1, 0], k=4)
    top = hits[0]
    assert top.candidate.metadata["title"] == "doc2"
    assert top.bm25_rank == 1 and top.vector_rank == 1
    assert all(hits[i].score >= hits[i + 1].score for i in range(len(hits) - 1))


def test_no_keyword_match_and_no_vectors_returns_nothing():
    assert hybrid_search("photosynthesis chlorophyll", cands()) == []


def test_context_and_sources_are_numbered_for_citations():
    hits = hybrid_search("tcp handshake", cands(), k=2)
    context = format_context(hits)
    sources = hits_to_sources(hits)
    assert context.startswith("[1] (doc2, page 3)")
    assert sources[0]["citation"] == 1 and sources[0]["page"] == 3
    assert format_context([]) == "No relevant course material was found."
