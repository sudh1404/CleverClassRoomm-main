import asyncio
import json

import pytest

import app.agents.study_agent as study
from tests.test_pdf_pipeline import make_pdf

SUMMARY = {
    "title": "Operating systems notes",
    "overview": "Covers deadlock and paging.",
    "sections": [
        {"heading": "Deadlock", "points": ["Four Coffman conditions"], "pages": [1]},
        {"heading": "Paging", "points": ["TLB caches translations"], "pages": [2]},
    ],
    "key_terms": [{"term": "TLB", "definition": "A cache of page table entries."}],
}


def test_document_text_has_page_markers(tmp_path):
    pdf = tmp_path / "os.pdf"
    make_pdf(str(pdf))
    text = study.document_text(str(pdf))
    assert "[Page 1]" in text and "[Page 2]" in text and "Coffman" in text
    assert len(study.document_text(str(pdf), max_chars=100)) <= 100


def test_summary_is_validated(tmp_path, monkeypatch):
    pdf = tmp_path / "os.pdf"
    make_pdf(str(pdf))

    async def fake_generate(prompt, **kwargs):
        assert kwargs["json_mode"] is True and "[Page 2]" in prompt
        return json.dumps(SUMMARY)

    monkeypatch.setattr(study, "generate", fake_generate)
    out = asyncio.run(study.summarize_document(str(pdf)))
    assert out["sections"][1]["pages"] == [2] and out["key_terms"][0]["term"] == "TLB"


def test_invalid_json_is_repaired_with_feedback(monkeypatch):
    prompts = []

    async def fake_generate(prompt, **kwargs):
        prompts.append(prompt)
        if len(prompts) == 1:
            return json.dumps({"title": "x", "overview": "y", "sections": []})  # violates min_length=1
        return json.dumps(SUMMARY)

    monkeypatch.setattr(study, "generate", fake_generate)
    out = asyncio.run(study.generate_structured("summarise", study.DocSummaryOut))
    assert out.title == SUMMARY["title"]
    assert "previous reply was invalid" in prompts[1]


def test_gives_up_after_retries(monkeypatch):
    async def fake_generate(prompt, **kwargs):
        return "not json"

    monkeypatch.setattr(study, "generate", fake_generate)
    with pytest.raises(ValueError):
        asyncio.run(study.generate_structured("x", study.FlashcardsOut))


def test_flashcards_are_deduplicated(tmp_path, monkeypatch):
    pdf = tmp_path / "os.pdf"
    make_pdf(str(pdf))
    cards = [{"front": "What is a TLB?", "back": "A cache.", "page": 2}, {"front": "what is a tlb?", "back": "Dup.", "page": 2},
             {"front": "Name a Coffman condition", "back": "Circular wait.", "page": 1}]

    async def fake_generate(prompt, **kwargs):
        return json.dumps({"cards": cards})

    monkeypatch.setattr(study, "generate", fake_generate)
    out = asyncio.run(study.make_flashcards(str(pdf), count=3))
    assert [c["front"] for c in out] == ["What is a TLB?", "Name a Coffman condition"]


def test_empty_document_is_rejected(tmp_path):
    empty = tmp_path / "blank.txt"
    empty.write_text("   ")
    with pytest.raises(ValueError):
        asyncio.run(study.summarize_document(str(empty)))


def test_pdf_pages_render_to_png(tmp_path):
    import fitz

    pdf = tmp_path / "os.pdf"
    make_pdf(str(pdf))
    with fitz.open(str(pdf)) as doc:
        png = doc[1].get_pixmap(matrix=fitz.Matrix(1.6, 1.6)).tobytes("png")
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


class FakeDoc:
    """Stands in for the StudyDoc database model."""

    def __init__(self, file_path):
        self.id = "abc"
        self.filename = "notes.pdf"
        self.title = "notes"
        self.file_path = file_path
        self.url = ""
        self.status = "processing"
        self.error = None
        self.page_count = 0
        self.chunk_count = 0
        self.index_key = "doc:abc"
        self.source_link = None
        self.saved = False

    async def save(self):
        self.saved = True


def _patch_db(monkeypatch, study_api, doc):
    class FakeModel:
        @staticmethod
        async def get(_id):
            return doc

    monkeypatch.setattr(study_api, "StudyDoc", FakeModel)
    monkeypatch.setattr(study_api, "PydanticObjectId", lambda x: x)


def test_background_processing_marks_document_ready(tmp_path, monkeypatch):
    import app.api.study as study_api

    pdf = tmp_path / "notes.pdf"
    make_pdf(str(pdf))
    doc = FakeDoc(str(pdf))
    _patch_db(monkeypatch, study_api, doc)

    async def fake_index(*args):
        return 7

    monkeypatch.setattr(study_api, "index_material", fake_index)
    asyncio.run(study_api.process_document("abc"))
    assert doc.status == "ready" and doc.page_count == 2 and doc.chunk_count == 7 and doc.saved


def test_background_processing_never_gets_stuck(tmp_path, monkeypatch):
    import app.api.study as study_api

    pdf = tmp_path / "notes.pdf"
    make_pdf(str(pdf))
    doc = FakeDoc(str(pdf))
    _patch_db(monkeypatch, study_api, doc)

    async def broken_index(*args):
        raise RuntimeError("embedding service down")

    monkeypatch.setattr(study_api, "index_material", broken_index)
    asyncio.run(study_api.process_document("abc"))
    assert doc.status == "failed" and "embedding service down" in doc.error and doc.saved


def test_unreadable_file_fails_with_a_clear_reason(tmp_path, monkeypatch):
    import app.api.study as study_api

    blank = tmp_path / "blank.txt"
    blank.write_text("  ")
    doc = FakeDoc(str(blank))
    _patch_db(monkeypatch, study_api, doc)
    asyncio.run(study_api.process_document("abc"))
    assert doc.status == "failed" and "Couldn't find any text" in doc.error


def test_documents_without_pages_never_show_page_numbers(tmp_path, monkeypatch):
    notes = tmp_path / "notes.txt"
    notes.write_text("Mitochondria produce ATP through cellular respiration. " * 5)
    invented = dict(SUMMARY, sections=[{"heading": "Cells", "points": ["ATP"], "pages": [1, 2, 7]}])

    async def fake_generate(prompt, **kwargs):
        if "flashcards" in prompt:
            return json.dumps({"cards": [{"front": "What makes ATP?", "back": "Mitochondria.", "page": 3}]})
        return json.dumps(invented)

    monkeypatch.setattr(study, "generate", fake_generate)
    assert asyncio.run(study.summarize_document(str(notes)))["sections"][0]["pages"] == []
    assert asyncio.run(study.make_flashcards(str(notes)))[0]["page"] is None


def test_page_numbers_outside_the_document_are_dropped(tmp_path, monkeypatch):
    pdf = tmp_path / "os.pdf"
    make_pdf(str(pdf))  # 2 pages
    invented = dict(SUMMARY, sections=[{"heading": "Paging", "points": ["TLB"], "pages": [2, 9]}])

    async def fake_generate(prompt, **kwargs):
        return json.dumps(invented)

    monkeypatch.setattr(study, "generate", fake_generate)
    assert asyncio.run(study.summarize_document(str(pdf)))["sections"][0]["pages"] == [2]
