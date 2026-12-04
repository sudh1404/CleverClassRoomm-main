"""Recognise a file from its contents, not its name, and give it the right extension.

Students upload files with missing or wrong extensions ("notes", "scan.txt" that is really a
PDF, Google exports). detect_kind() looks at the first bytes (and inside zip containers), and
normalize_file() renames the file so the rest of the app can rely on the extension.
"""
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Optional

# kind -> extension the rest of the app understands
EXTENSIONS = {
    "pdf": ".pdf",
    "png": ".png",
    "jpeg": ".jpg",
    "gif": ".gif",
    "webp": ".webp",
    "bmp": ".bmp",
    "tiff": ".tiff",
    "docx": ".docx",
    "pptx": ".pptx",
    "xlsx": ".xlsx",
    "odt": ".odt",
    "odp": ".odp",
    "ods": ".ods",
    "epub": ".epub",
    "rtf": ".rtf",
    "html": ".html",
    "csv": ".csv",
    "text": ".txt",
}

# Formats only LibreOffice can open (old binary Office files, etc.)
LEGACY_KINDS = {"legacy_office"}


def _zip_kind(path: Path) -> Optional[str]:
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "mimetype" in names:
                mime = z.read("mimetype").decode("ascii", "ignore").strip()
                if mime == "application/epub+zip":
                    return "epub"
                if mime.endswith("opendocument.text"):
                    return "odt"
                if mime.endswith("opendocument.presentation"):
                    return "odp"
                if mime.endswith("opendocument.spreadsheet"):
                    return "ods"
            if "[Content_Types].xml" in names:
                if any(n.startswith("word/") for n in names):
                    return "docx"
                if any(n.startswith("ppt/") for n in names):
                    return "pptx"
                if any(n.startswith("xl/") for n in names):
                    return "xlsx"
    except zipfile.BadZipFile:
        return None
    return None


def _looks_like_text(head: bytes) -> bool:
    if not head or b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
        return True
    except UnicodeDecodeError as e:
        # A multi-byte character cut off at the end of the sample is still text.
        if e.start >= len(head) - 4:
            return True
        try:
            head.decode("cp1252")  # common for Windows-saved text
            return sum(ch < 32 and ch not in (9, 10, 13) for ch in head) < len(head) * 0.01
        except UnicodeDecodeError:
            return False


def detect_kind(file_path: str) -> str:
    """Return a kind from EXTENSIONS, "legacy_office", or "unknown"."""
    path = Path(file_path)
    with open(path, "rb") as f:
        head = f.read(8192)

    if b"%PDF-" in head[:1024]:
        return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"BM"):
        return "bmp"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if head.startswith(b"PK\x03\x04"):
        return _zip_kind(path) or "unknown"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "legacy_office"  # .doc / .ppt / .xls
    if head.lstrip().startswith(b"{\\rtf"):
        return "rtf"

    if _looks_like_text(head):
        sample = head.decode("utf-8", "ignore").lstrip().lower()
        if sample.startswith(("<!doctype html", "<html")) or "<body" in sample[:4000]:
            return "html"
        if path.suffix.lower() == ".csv":
            return "csv"
        return "text"
    return "unknown"


def find_libreoffice() -> Optional[str]:
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in (
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ):
        if Path(candidate).exists():
            return candidate
    return None


class UnsupportedFile(ValueError):
    """The file can't be read; the message says what to do instead."""


def convert_with_libreoffice(file_path: str) -> str:
    soffice = find_libreoffice()
    if not soffice:
        raise UnsupportedFile(
            "This looks like an old Office file (.doc, .ppt or .xls). Save it as DOCX, PPTX or PDF and upload "
            "it again, or install LibreOffice so these are converted automatically."
        )
    out_dir = Path(file_path).parent
    subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), file_path],
        capture_output=True,
        timeout=180,
        check=False,
    )
    pdf = Path(file_path).with_suffix(".pdf")
    if not pdf.exists():
        raise UnsupportedFile("LibreOffice couldn't convert this file. Try saving it as PDF first.")
    Path(file_path).unlink(missing_ok=True)
    return str(pdf)


def normalize_file(file_path: str) -> str:
    """Give the file the extension that matches its real contents. Returns the new path."""
    kind = detect_kind(file_path)
    if kind in LEGACY_KINDS:
        # LibreOffice needs a matching extension to pick the right importer; it sniffs the rest.
        return convert_with_libreoffice(file_path)
    if kind == "unknown":
        raise UnsupportedFile(
            "This file type isn't supported. Upload a PDF, image, Word, PowerPoint, Excel, OpenDocument, "
            "EPUB, HTML or text file."
        )
    path = Path(file_path)
    target = path.with_suffix(EXTENSIONS[kind])
    if kind == "text" and path.suffix.lower() in TEXTLIKE_SUFFIXES:
        return file_path  # keep .py, .md, .json, ... as they are
    if target != path:
        path.rename(target)
    return str(target)


TEXTLIKE_SUFFIXES = {
    ".txt", ".md", ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".h", ".cpp", ".cs", ".go", ".rs",
    ".rb", ".php", ".sql", ".json", ".yaml", ".yml", ".xml", ".tex", ".ipynb", ".r", ".kt", ".swift", ".sh",
}
