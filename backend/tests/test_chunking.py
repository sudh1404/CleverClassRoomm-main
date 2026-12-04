import pytest

from app.rag.chunking import chunk_pages, chunk_text


def words(n, prefix="w"):
    return " ".join(f"{prefix}{i}" for i in range(n))


def test_chunks_keep_page_numbers_and_never_cross_pages():
    chunks = chunk_pages([(1, words(50, "a")), (2, words(50, "b"))], chunk_words=30, overlap_words=10)
    assert {c.page for c in chunks} == {1, 2}
    for c in chunks:
        prefixes = {w[0] for w in c.text.split()}
        assert len(prefixes) == 1  # a chunk only contains words from one page


def test_overlap_between_consecutive_chunks():
    chunks = chunk_text(words(100), chunk_words=40, overlap_words=10)
    first, second = chunks[0].text.split(), chunks[1].text.split()
    assert first[-10:] == second[:10]
    assert chunks[-1].text.split()[-1] == "w99"  # nothing is lost at the end


def test_short_fragments_are_dropped():
    assert chunk_pages([(1, "Page 3"), (2, words(5))]) == []


def test_chunk_indexes_are_sequential():
    chunks = chunk_text(words(400), chunk_words=50, overlap_words=10)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_overlap_must_be_smaller_than_chunk():
    with pytest.raises(ValueError):
        chunk_text(words(50), chunk_words=10, overlap_words=10)
