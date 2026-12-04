import fitz

from app.rag.chunking import chunk_pages
from app.rag.retriever import Candidate, hybrid_search
from app.utils.file_utils import extract_pages

PAGE_TEXT = [
    "Deadlock happens when processes wait on each other forever. The four Coffman conditions are "
    "mutual exclusion, hold and wait, no preemption and circular wait. " * 3,
    "Paging splits memory into fixed-size frames. A page table maps virtual pages to physical frames, "
    "and the TLB caches recent translations to make lookups fast. " * 3,
]


def make_pdf(path):
    doc = fitz.open()
    for text in PAGE_TEXT:
        page = doc.new_page()
        page.insert_textbox(fitz.Rect(40, 40, 560, 800), text, fontsize=10)
    doc.save(path)


def test_pdf_to_cited_answer_source(tmp_path):
    pdf = tmp_path / "os_notes.pdf"
    make_pdf(str(pdf))

    pages = extract_pages(str(pdf))
    assert [p for p, _ in pages] == [1, 2]

    chunks = chunk_pages(pages, chunk_words=60, overlap_words=10)
    candidates = [Candidate(text=c.text, metadata={"title": "OS notes", "page": c.page}) for c in chunks]
    hits = hybrid_search("what does the TLB do in paging?", candidates, k=1)
    assert hits[0].candidate.metadata["page"] == 2


def test_unsupported_or_missing_files_give_no_pages(tmp_path):
    assert extract_pages(str(tmp_path / "missing.pdf")) == []
    other = tmp_path / "image.png"
    other.write_bytes(b"\x89PNG")
    assert extract_pages(str(other)) == []
