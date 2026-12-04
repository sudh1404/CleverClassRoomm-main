"""Every supported format is recognised from its contents, even with a wrong or missing extension."""
import asyncio
import io
import zipfile

import fitz
import httpx
import pytest

import app.utils.link_import as link_import
from app.utils.file_types import UnsupportedFile, detect_kind, normalize_file
from app.utils.file_utils import extract_pages, extract_pages_any, extract_text_from_file
from app.utils.ocr import convert_file

SENTENCE = "Photosynthesis converts light energy into chemical energy stored in glucose."


def make_pdf_bytes():
    doc = fitz.open()
    doc.new_page().insert_textbox(fitz.Rect(40, 40, 560, 800), SENTENCE * 3, fontsize=10)
    return doc.tobytes()


def make_png_bytes():
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 40, 30), False)
    pix.clear_with(220)
    return pix.tobytes("png")


def make_docx_bytes():
    from docx import Document

    d = Document()
    d.add_paragraph(SENTENCE)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_pptx_bytes():
    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Biology"
    slide.placeholders[1].text = SENTENCE
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def make_xlsx_bytes():
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Marks"
    ws.append(["Student", "Score"])
    ws.append(["Asha", 92])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def make_odt_bytes(kind="text"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", f"application/vnd.oasis.opendocument.{kind}")
        if kind == "presentation":
            body = '<draw:page draw:name="1"><text:p>Slide one about cells</text:p></draw:page><draw:page draw:name="2"><text:p>Slide two about DNA</text:p></draw:page>'
        else:
            body = f"<text:h>Notes</text:h><text:p>{SENTENCE}</text:p>"
        z.writestr("content.xml", f'<?xml version="1.0"?><office:document-content><office:body>{body}</office:body></office:document-content>')
    return buf.getvalue()


def make_epub_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("OEBPS/content.opf", '<package><manifest><item id="c1" href="ch1.xhtml"/><item id="c2" href="ch2.xhtml"/></manifest><spine><itemref idref="c2"/><itemref idref="c1"/></spine></package>')
        z.writestr("OEBPS/ch1.xhtml", "<html><body><p>Chapter one: cells.</p></body></html>")
        z.writestr("OEBPS/ch2.xhtml", "<html><body><p>Chapter two: energy.</p></body></html>")
    return buf.getvalue()


SAMPLES = {
    "pdf": make_pdf_bytes,
    "png": make_png_bytes,
    "jpeg": lambda: fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 20, 20), False).tobytes("jpeg"),
    "docx": make_docx_bytes,
    "pptx": make_pptx_bytes,
    "xlsx": make_xlsx_bytes,
    "odt": make_odt_bytes,
    "odp": lambda: make_odt_bytes("presentation"),
    "epub": make_epub_bytes,
    "rtf": lambda: b"{\\rtf1\\ansi " + SENTENCE.encode() + b"}",
    "html": lambda: f"<!DOCTYPE html><html><head><title>T</title><script>var x=1;</script></head><body><p>{SENTENCE}</p></body></html>".encode(),
    "text": lambda: SENTENCE.encode(),
    "legacy_office": lambda: b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 600,
}


@pytest.mark.parametrize("kind", list(SAMPLES))
@pytest.mark.parametrize("name", ["upload", "upload.bin", "upload.txt"])  # missing, odd and wrong extensions
def test_kind_is_detected_from_contents(tmp_path, kind, name):
    path = tmp_path / name
    path.write_bytes(SAMPLES[kind]())
    assert detect_kind(str(path)) == kind


@pytest.mark.parametrize("kind", ["pdf", "docx", "pptx", "xlsx", "odt", "epub", "rtf", "html", "text"])
def test_files_without_extensions_are_renamed_and_read(tmp_path, kind):
    path = tmp_path / "mystery"
    path.write_bytes(SAMPLES[kind]())
    fixed = normalize_file(str(path))
    text = " ".join(t for _, t in extract_pages(fixed))
    expected = {"xlsx": "Asha | 92", "epub": "Chapter one: cells."}.get(kind, "Photosynthesis")
    assert expected in text


def test_html_drops_scripts_and_odp_keeps_slides(tmp_path):
    html = tmp_path / "page"
    html.write_bytes(SAMPLES["html"]())
    assert "var x" not in extract_pages(normalize_file(str(html)))[0][1]

    odp = tmp_path / "deck"
    odp.write_bytes(SAMPLES["odp"]())
    assert extract_pages(normalize_file(str(odp))) == [(1, "Slide one about cells"), (2, "Slide two about DNA")]


def test_epub_follows_reading_order(tmp_path):
    book = tmp_path / "book"
    book.write_bytes(make_epub_bytes())
    pages = extract_pages(normalize_file(str(book)))
    assert [t for _, t in pages] == ["Chapter two: energy.", "Chapter one: cells."]


def test_images_with_any_name_become_pdfs(tmp_path):
    img = tmp_path / "IMG_2041"
    img.write_bytes(make_png_bytes())
    out = convert_file(str(img))
    assert out.endswith(".pdf")


def test_code_files_keep_their_extension(tmp_path):
    code = tmp_path / "solution.py"
    code.write_text("def add(a, b):\n    return a + b\n")
    assert normalize_file(str(code)) == str(code)


def test_unknown_binary_is_rejected_with_advice(tmp_path):
    blob = tmp_path / "blob.dat"
    blob.write_bytes(bytes(range(256)) * 20)
    with pytest.raises(UnsupportedFile, match="isn't supported"):
        normalize_file(str(blob))


def test_old_office_files_explain_what_to_do(tmp_path, monkeypatch):
    import app.utils.file_types as ft

    monkeypatch.setattr(ft, "find_libreoffice", lambda: None)
    old = tmp_path / "essay.doc"
    old.write_bytes(SAMPLES["legacy_office"]())
    with pytest.raises(UnsupportedFile, match="LibreOffice"):
        normalize_file(str(old))


def test_stored_files_with_wrong_extensions_can_still_be_graded(tmp_path):
    wrong = tmp_path / "submission.py"  # actually a PDF
    wrong.write_bytes(make_pdf_bytes())
    assert "Photosynthesis" in extract_text_from_file(str(wrong))
    assert extract_pages_any(str(wrong))[0][0] == 1


@pytest.mark.parametrize(
    "link, expected",
    [
        ("https://docs.google.com/document/d/AbC_123/edit?usp=sharing", "https://docs.google.com/document/d/AbC_123/export?format=pdf"),
        ("https://docs.google.com/presentation/d/XyZ-9/edit#slide=id.p", "https://docs.google.com/presentation/d/XyZ-9/export/pdf"),
        ("https://docs.google.com/spreadsheets/d/S1/edit#gid=0", "https://docs.google.com/spreadsheets/d/S1/export?format=pdf"),
        ("https://drive.google.com/file/d/F9/view?usp=sharing", "https://drive.google.com/uc?export=download&id=F9"),
        ("https://example.com/notes.pdf", "https://example.com/notes.pdf"),
    ],
)
def test_google_links_become_export_links(link, expected):
    assert link_import.export_url(link) == expected


def _mock_client(monkeypatch, handler):
    real = httpx.AsyncClient

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real(*args, **kwargs)

    monkeypatch.setattr(link_import.httpx, "AsyncClient", factory)


def test_public_google_doc_downloads_as_pdf(tmp_path, monkeypatch):
    def handler(request):
        assert "export?format=pdf" in str(request.url)
        return httpx.Response(200, content=make_pdf_bytes(), headers={
            "content-type": "application/pdf", "content-disposition": 'attachment; filename="Biology notes.pdf"'})

    _mock_client(monkeypatch, handler)
    path, title = asyncio.run(link_import.download("https://docs.google.com/document/d/abc/edit", tmp_path / "x"))
    assert title == "Biology notes" and detect_kind(str(path)) == "pdf"


def test_private_google_doc_gives_sharing_instructions(tmp_path, monkeypatch):
    _mock_client(monkeypatch, lambda r: httpx.Response(200, text="<html>Sign in</html>", headers={"content-type": "text/html"}))
    with pytest.raises(link_import.LinkError, match="Anyone with the link"):
        asyncio.run(link_import.download("https://docs.google.com/document/d/abc/edit", tmp_path / "x"))


def test_web_page_is_saved_as_html_with_its_title(tmp_path, monkeypatch):
    page = f"<html><head><title>Cell biology basics</title></head><body><p>{SENTENCE}</p></body></html>"
    _mock_client(monkeypatch, lambda r: httpx.Response(200, text=page, headers={"content-type": "text/html; charset=utf-8"}))
    path, title = asyncio.run(link_import.download("https://example.com/cells", tmp_path / "x"))
    assert title == "Cell biology basics" and path.suffix == ".html"
    assert "Photosynthesis" in extract_pages(str(path))[0][1]


def test_bad_links_are_rejected(tmp_path):
    with pytest.raises(link_import.LinkError):
        asyncio.run(link_import.download("notes.pdf", tmp_path / "x"))
