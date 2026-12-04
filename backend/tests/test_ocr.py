import asyncio
import json

import fitz
import pytest

import app.utils.ocr as ocr
from app.utils.file_utils import extract_pages

TEXT_PAGE = "Paging splits memory into fixed-size frames and a page table maps pages to frames. " * 3


def make_mixed_pdf(path, scanned_pages=(2, 3)):
    """Page 1 has real text; the scanned pages contain only an image (no selectable text)."""
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 40), False)
    pix.clear_with(200)
    doc = fitz.open()
    for n in range(1, 4):
        page = doc.new_page()
        if n in scanned_pages:
            page.insert_image(fitz.Rect(50, 50, 350, 250), pixmap=pix)
        else:
            page.insert_textbox(fitz.Rect(40, 40, 560, 800), TEXT_PAGE, fontsize=10)
    doc.save(path)


def test_only_pages_without_text_need_ocr(tmp_path):
    pdf = tmp_path / "scan.pdf"
    make_mixed_pdf(str(pdf))
    assert ocr.pages_needing_ocr(str(pdf)) == [2, 3]


def test_ocr_text_is_merged_and_cached(tmp_path, monkeypatch):
    pdf = tmp_path / "scan.pdf"
    make_mixed_pdf(str(pdf))
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    calls = []

    async def fake_generate(prompt, *, parts=None, **kwargs):
        calls.append(parts)
        assert parts[0].inline_data.mime_type == "application/pdf"
        with fitz.open("pdf", parts[0].inline_data.data) as sub:
            n = len(sub)  # the request only contains the scanned pages
        return json.dumps({"pages": [{"page": i, "text": f"Handwritten notes on deadlock, part {i}"} for i in range(1, n + 1)]})

    monkeypatch.setattr(ocr, "generate", fake_generate)
    assert asyncio.run(ocr.ensure_ocr(str(pdf))) == 2

    pages = dict(extract_pages(str(pdf)))
    assert "Paging splits memory" in pages[1]  # real text is kept
    assert pages[2] == "Handwritten notes on deadlock, part 1"
    assert pages[3] == "Handwritten notes on deadlock, part 2"

    # Second run: everything is cached, no new model calls.
    assert asyncio.run(ocr.ensure_ocr(str(pdf))) == 0
    assert len(calls) == 1


def test_large_scans_are_split_into_batches(tmp_path, monkeypatch):
    pdf = tmp_path / "big.pdf"
    make_mixed_pdf(str(pdf), scanned_pages=(1, 2, 3))
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(ocr, "PAGES_PER_REQUEST", 2)
    sizes = []

    async def fake_generate(prompt, *, parts=None, **kwargs):
        with fitz.open("pdf", parts[0].inline_data.data) as sub:
            sizes.append(len(sub))
            return json.dumps({"pages": [{"page": i, "text": "x" * 50} for i in range(1, len(sub) + 1)]})

    monkeypatch.setattr(ocr, "generate", fake_generate)
    assert asyncio.run(ocr.ensure_ocr(str(pdf))) == 3
    assert sorted(sizes) == [1, 2]


def test_a_failed_batch_does_not_break_the_upload(tmp_path, monkeypatch):
    pdf = tmp_path / "scan.pdf"
    make_mixed_pdf(str(pdf))
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    async def broken(prompt, **kwargs):
        raise RuntimeError("429 rate limited")

    monkeypatch.setattr(ocr, "generate", broken)
    with pytest.raises(ocr.OcrError, match="free-tier limit"):
        asyncio.run(ocr.ensure_ocr(str(pdf)))
    assert "Paging" in dict(extract_pages(str(pdf)))[1]  # real text is still there


def test_no_api_key_gives_a_clear_error(tmp_path):
    pdf = tmp_path / "scan.pdf"
    make_mixed_pdf(str(pdf))
    with pytest.raises(ocr.OcrError, match="GOOGLE_API_KEY"):
        asyncio.run(ocr.ensure_ocr(str(pdf)))


def test_text_pdfs_never_need_the_api(tmp_path):
    pdf = tmp_path / "text.pdf"
    make_mixed_pdf(str(pdf), scanned_pages=())
    assert asyncio.run(ocr.ensure_ocr(str(pdf))) == 0


@pytest.mark.parametrize(
    "reply",
    [
        {"pages": [{"page": 1, "text": "A"}, {"page": 2, "text": "B"}]},            # numbers within the batch
        {"pages": [{"page": 5, "text": "A"}, {"page": 9, "text": "B"}]},            # original page numbers
        {"pages": [{"page_number": "x", "content": "A"}, {"content": "B"}]},        # odd keys: use order
        [{"text": "A"}, {"text": "B"}],                                             # bare list
    ],
)
def test_page_mapping_is_robust(reply):
    assert ocr._map_pages(reply, [5, 9]) == {5: "A", 9: "B"}


def test_empty_model_reply_is_reported(tmp_path, monkeypatch):
    pdf = tmp_path / "scan.pdf"
    make_mixed_pdf(str(pdf))
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    async def empty(prompt, **kwargs):
        return '{"pages": []}'

    monkeypatch.setattr(ocr, "generate", empty)
    with pytest.raises(ocr.OcrError, match="returned no text"):
        asyncio.run(ocr.ensure_ocr(str(pdf)))


def test_images_become_one_page_pdfs(tmp_path):
    img = tmp_path / "photo.png"
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 80, 60), False)
    pix.clear_with(255)
    pix.save(str(img))
    pdf_path = ocr.image_to_pdf(str(img))
    assert pdf_path.endswith("photo.pdf") and not img.exists()
    with fitz.open(pdf_path) as doc:
        assert len(doc) == 1
    assert ocr.pages_needing_ocr(pdf_path) == [1]


def test_docx_text_is_extracted(tmp_path):
    from docx import Document

    path = tmp_path / "notes.docx"
    d = Document()
    d.add_paragraph("Normalisation removes redundancy.")
    table = d.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "3NF"
    table.rows[0].cells[1].text = "No transitive dependencies"
    d.save(str(path))
    text = extract_pages(str(path))[0][1]
    assert "Normalisation removes redundancy." in text and "3NF | No transitive dependencies" in text


def test_oversized_batches_are_split(tmp_path, monkeypatch):
    pdf = tmp_path / "big.pdf"
    make_mixed_pdf(str(pdf), scanned_pages=(1, 2, 3))
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(ocr, "MAX_REQUEST_BYTES", 1)  # force every request to be "too big"
    mimes = []

    async def fake_generate(prompt, *, parts=None, **kwargs):
        mimes.append(parts[0].inline_data.mime_type)
        return json.dumps({"pages": [{"page": 1, "text": "y" * 50}]})

    monkeypatch.setattr(ocr, "generate", fake_generate)
    assert asyncio.run(ocr.ensure_ocr(str(pdf))) == 3
    assert mimes == ["image/jpeg"] * 3  # split down to single pages, sent as compressed images


def test_error_messages_are_actionable(monkeypatch):
    monkeypatch.setattr(ocr, "OCR_MODEL", "some-model")
    assert "OCR_MODEL" in ocr._explain("404 NOT_FOUND models/some-model is not found")
    assert "GOOGLE_API_KEY" in ocr._explain("403 PERMISSION_DENIED")
    assert ocr._explain("boom").startswith("OCR failed: boom")


def _png_bytes():
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 80, 60), False)
    pix.clear_with(180)
    return pix.tobytes("png")


def test_picture_only_slides_become_a_pdf(tmp_path):
    import io

    from pptx import Presentation
    from pptx.util import Inches

    path = tmp_path / "slides.pptx"
    prs = Presentation()
    for _ in range(2):
        slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank layout
        slide.shapes.add_picture(io.BytesIO(_png_bytes()), Inches(1), Inches(1), Inches(4), Inches(3))
    prs.save(str(path))

    pdf_path = ocr.picture_slides_to_pdf(str(path))
    assert pdf_path and pdf_path.endswith(".pdf") and not path.exists()
    with fitz.open(pdf_path) as doc:
        assert len(doc) == 2 and doc[0].get_images()
    assert ocr.pages_needing_ocr(pdf_path) == [1, 2]


def test_slides_with_real_text_are_left_alone(tmp_path):
    from pptx import Presentation

    path = tmp_path / "text_slides.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Normalisation"
    slide.placeholders[1].text = "First normal form requires atomic values in every column of every row."
    prs.save(str(path))
    assert ocr.picture_slides_to_pdf(str(path)) is None and path.exists()
