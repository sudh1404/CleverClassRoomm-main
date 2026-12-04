"""Turn any supported document into text, page by page, so answers can cite where they came from.

The file's extension is trusted here because uploads are first passed through
app.utils.file_types.normalize_file(), which renames files to match their real contents.
"""
import csv
import io
import os
import re
import zipfile
from html.parser import HTMLParser

import fitz  # PyMuPDF
from pptx import Presentation

from app.utils.file_types import TEXTLIKE_SUFFIXES

MIN_PAGE_TEXT = 40


def _load_ocr(file_path: str) -> dict[int, str]:
    from app.utils.ocr import load_ocr  # local import avoids a circular import

    return load_ocr(file_path)


class _HTMLText(HTMLParser):
    """Visible text from HTML/XHTML, with line breaks at block elements."""

    BLOCKS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table",
              "text:p", "text:h", "text:list-item", "table:table-row", "draw:page"}
    SKIP = {"script", "style", "noscript", "head", "nav", "footer", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)

    def text(self) -> str:
        raw = "".join(self.parts)
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def html_to_text(html: str) -> str:
    parser = _HTMLText()
    parser.feed(html)
    return parser.text()


def _read_text(file_path: str) -> str:
    with open(file_path, "rb") as f:
        raw = f.read()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def _pdf_pages(file_path):
    with fitz.open(file_path) as doc:
        pages = [(i + 1, page.get_text()) for i, page in enumerate(doc)]
    ocr = _load_ocr(file_path)  # text read from scanned pages (see app/utils/ocr.py)
    if ocr:
        pages = [(n, ocr[n] if n in ocr and len(t.strip()) < MIN_PAGE_TEXT else t) for n, t in pages]
    return pages


def _docx_pages(file_path):
    from docx import Document as DocxDocument

    doc = DocxDocument(file_path)
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return [(None, "\n".join(parts))]


def _pptx_pages(file_path):
    prs = Presentation(file_path)
    pages = []
    for i, slide in enumerate(prs.slides, start=1):
        texts = [shape.text for shape in slide.shapes if hasattr(shape, "text")]
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                texts.append(f"Speaker notes: {notes}")
        pages.append((i, "\n".join(texts)))
    return pages


def _xlsx_pages(file_path):
    """One 'page' per sheet, written as rows of cells."""
    from openpyxl import load_workbook

    wb = load_workbook(file_path, read_only=True, data_only=True)
    pages = []
    for i, ws in enumerate(wb.worksheets, start=1):
        rows = []
        for row in ws.iter_rows(values_only=True):
            cells = ["" if v is None else str(v) for v in row]
            if any(cells):
                rows.append(" | ".join(cells).rstrip(" |"))
            if len(rows) >= 5000:
                break
        pages.append((i, f"Sheet: {ws.title}\n" + "\n".join(rows)))
    wb.close()
    return pages


def _csv_pages(file_path):
    text = _read_text(file_path)
    rows = [" | ".join(r) for r in csv.reader(io.StringIO(text))]
    return [(None, "\n".join(rows))]


def _opendocument_pages(file_path):
    """ODT/ODP/ODS (LibreOffice, Google Docs 'OpenDocument' downloads). ODP gives one page per slide."""
    with zipfile.ZipFile(file_path) as z:
        xml = z.read("content.xml").decode("utf-8", "ignore")
    if file_path.lower().endswith(".odp"):
        slides = re.split(r"<draw:page\b", xml)[1:]
        return [(i, html_to_text("<draw:page" + s)) for i, s in enumerate(slides, start=1)]
    return [(None, html_to_text(xml))]


def _epub_pages(file_path):
    """One 'page' per chapter file, in the book's reading order when it can be found."""
    with zipfile.ZipFile(file_path) as z:
        names = z.namelist()
        order = []
        opf = next((n for n in names if n.endswith(".opf")), None)
        if opf:
            content = z.read(opf).decode("utf-8", "ignore")
            manifest = dict(re.findall(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"', content))
            manifest.update({k: v for v, k in re.findall(r'<item\b[^>]*\bhref="([^"]+)"[^>]*\bid="([^"]+)"', content)})
            base = opf.rsplit("/", 1)[0] + "/" if "/" in opf else ""
            for idref in re.findall(r'<itemref\b[^>]*\bidref="([^"]+)"', content):
                if idref in manifest:
                    order.append(base + manifest[idref])
        chapters = [n for n in order if n in names] or sorted(
            n for n in names if n.lower().endswith((".xhtml", ".html", ".htm"))
        )
        pages = []
        for name in chapters:
            text = html_to_text(z.read(name).decode("utf-8", "ignore"))
            if text.strip():
                pages.append((len(pages) + 1, text))
        return pages


def _rtf_pages(file_path):
    from striprtf.striprtf import rtf_to_text

    return [(None, rtf_to_text(_read_text(file_path)))]


def _html_pages(file_path):
    return [(None, html_to_text(_read_text(file_path)))]


_HANDLERS = {
    ".pdf": _pdf_pages,
    ".docx": _docx_pages,
    ".pptx": _pptx_pages,
    ".xlsx": _xlsx_pages,
    ".csv": _csv_pages,
    ".odt": _opendocument_pages,
    ".odp": _opendocument_pages,
    ".ods": _opendocument_pages,
    ".epub": _epub_pages,
    ".rtf": _rtf_pages,
    ".html": _html_pages,
    ".htm": _html_pages,
}


def extract_pages(file_path: str) -> list[tuple[int | None, str]]:
    """Extract text page by page as [(page_number, text), ...].

    PDFs give one entry per page, slides one per slide, spreadsheets one per sheet and EPUBs one
    per chapter; other documents give a single entry with page None. Unreadable files return [].
    """
    if not os.path.exists(file_path):
        return []
    ext = os.path.splitext(file_path)[1].lower()
    try:
        handler = _HANDLERS.get(ext)
        if handler:
            return handler(file_path)
        if ext in TEXTLIKE_SUFFIXES:
            return [(None, _read_text(file_path))]
    except Exception as e:
        print(f"Error extracting pages from {file_path}: {e}")
    return []


def extract_pages_any(file_path: str) -> list[tuple[int | None, str]]:
    """Like extract_pages, but trusts the file's contents over its name: a PDF saved as
    "answer.py" is read as a PDF. Files whose name is wrong are read through a temporary copy."""
    import shutil
    import tempfile

    from app.utils.file_types import EXTENSIONS, detect_kind

    kind = detect_kind(file_path)
    suffix = os.path.splitext(file_path)[1].lower()
    ext = EXTENSIONS.get(kind)
    name_matches = (
        ext is None
        or suffix == ext
        or (kind == "jpeg" and suffix == ".jpeg")
        or (kind == "text" and suffix in TEXTLIKE_SUFFIXES)
    )
    if name_matches:
        return extract_pages(file_path)
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "file" + ext)
        shutil.copyfile(file_path, copy)
        return extract_pages(copy)


def extract_text_from_file(file_path: str) -> str:
    """All of a file's text in one string (used by the assignment evaluator)."""
    if not os.path.exists(file_path):
        return ""
    pages = extract_pages_any(file_path)
    if not pages:
        return f"[Unsupported or unreadable file: {os.path.basename(file_path)}]"
    return "\n\n".join(text for _, text in pages)
