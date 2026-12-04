"""OCR for scanned PDFs and images, using Gemini's vision (no extra install needed).

Only pages without selectable text are sent to the model, a few pages per request.
The recognised text is saved next to the file as <file>.ocr.json, so each page is read once;
extract_pages() then merges it in automatically.
"""
import asyncio
import json
from pathlib import Path

import fitz  # PyMuPDF
from google.genai import types
from pydantic import BaseModel

from app.llm_client import generate
from app.llm_config import OCR_MODEL, get_api_key
from app.schemas.llm_outputs import parse_json_reply

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
MIN_TEXT_CHARS = 40  # a page with less selectable text than this is treated as scanned
PAGES_PER_REQUEST = 5
CONCURRENCY = 2
MAX_REQUEST_BYTES = 15 * 1024 * 1024  # Gemini's inline limit is ~20 MB per request

OCR_PROMPT = """Transcribe all text on every page of this PDF, including handwriting, tables and text in diagrams.
Keep the reading order and paragraph breaks. Write tables as simple rows of text. Do not summarise or add anything.
Return ONLY JSON: {"pages": [{"page": <page number within this PDF, starting at 1>, "text": "..."}]}"""


class OcrPage(BaseModel):
    page: int
    text: str


class OcrResult(BaseModel):
    pages: list[OcrPage]


class OcrError(RuntimeError):
    """OCR was needed but every request failed; the message says why."""


def sidecar_path(file_path: str) -> Path:
    return Path(f"{file_path}.ocr.json")


def load_ocr(file_path: str) -> dict[int, str]:
    path = sidecar_path(file_path)
    if not path.exists():
        return {}
    try:
        return {int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    except (ValueError, json.JSONDecodeError):
        return {}


def image_to_pdf(image_path: str) -> str:
    """Convert a photo or scan to a one-page PDF, so it can be viewed, OCR'd and cited like any PDF."""
    pdf_path = str(Path(image_path).with_suffix(".pdf"))
    with fitz.open(image_path) as img:
        pdf_bytes = img.convert_to_pdf()
    with fitz.open("pdf", pdf_bytes) as pdf:
        pdf.save(pdf_path)
    Path(image_path).unlink(missing_ok=True)
    return pdf_path


def picture_slides_to_pdf(pptx_path: str) -> str | None:
    """If a PowerPoint's slides are mostly pictures (exported or scanned slides), rebuild it as a
    PDF with one page per slide, so the pictures can be read with OCR. Returns the PDF path,
    or None when the deck already has real text."""
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    prs = Presentation(pptx_path)
    slides = list(prs.slides)
    if not slides:
        return None
    text_chars = sum(len(sh.text.strip()) for sl in slides for sh in sl.shapes if hasattr(sh, "text"))
    if text_chars >= MIN_TEXT_CHARS * len(slides):
        return None

    width, height = prs.slide_width or 9144000, prs.slide_height or 5143500
    scale = 720 / max(width, height)  # fit the longer side into 720 points
    pdf = fitz.open()
    for slide in slides:
        page = pdf.new_page(width=width * scale, height=height * scale)
        for shape in slide.shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                rect = fitz.Rect(shape.left * scale, shape.top * scale,
                                 (shape.left + shape.width) * scale, (shape.top + shape.height) * scale)
                try:
                    page.insert_image(rect, stream=shape.image.blob)
                except Exception as e:
                    print(f"[OCR] Skipped an unreadable picture: {e}")
    pdf_path = str(Path(pptx_path).with_suffix(".pdf"))
    pdf.save(pdf_path)
    pdf.close()
    Path(pptx_path).unlink(missing_ok=True)
    return pdf_path


def pages_needing_ocr(file_path: str) -> list[int]:
    """1-based numbers of PDF pages that have (almost) no selectable text."""
    if not file_path.lower().endswith(".pdf") or not Path(file_path).exists():
        return []
    done = load_ocr(file_path)
    with fitz.open(file_path) as pdf:
        return [
            i + 1
            for i, page in enumerate(pdf)
            if len(page.get_text().strip()) < MIN_TEXT_CHARS and (i + 1) not in done
        ]


def _batches(pages: list[int], size: int) -> list[list[int]]:
    return [pages[i : i + size] for i in range(0, len(pages), size)]


def _sub_pdf(file_path: str, pages: list[int]) -> bytes:
    with fitz.open(file_path) as src, fitz.open() as out:
        for p in pages:
            out.insert_pdf(src, from_page=p - 1, to_page=p - 1)
        return out.tobytes()


def _page_as_jpeg(file_path: str, page: int) -> bytes:
    with fitz.open(file_path) as src:
        return src[page - 1].get_pixmap(dpi=150).tobytes("jpeg")


async def _ocr_batch(file_path: str, pages: list[int]) -> dict[int, str]:
    data = await asyncio.to_thread(_sub_pdf, file_path, pages)
    if len(data) > MAX_REQUEST_BYTES:
        if len(pages) > 1:  # too big: split the batch in half
            mid = len(pages) // 2
            return {**await _ocr_batch(file_path, pages[:mid]), **await _ocr_batch(file_path, pages[mid:])}
        jpeg = await asyncio.to_thread(_page_as_jpeg, file_path, pages[0])
        part = types.Part.from_bytes(data=jpeg, mime_type="image/jpeg")
    else:
        part = types.Part.from_bytes(data=data, mime_type="application/pdf")
    reply = await generate(OCR_PROMPT, parts=[part], schema=OcrResult, temperature=0.0, model=OCR_MODEL)
    return _map_pages(parse_json_reply(reply), pages)


def _map_pages(data, pages: list[int]) -> dict[int, str]:
    """Match the model's transcriptions to our page numbers.

    Uses the page numbers it returned when they are valid (1..len(pages) within the batch,
    or the original page numbers); otherwise falls back to the order of the items.
    """
    items = data.get("pages", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    items = [i for i in items if isinstance(i, dict)]
    texts = [str(i.get("text") or i.get("content") or "").strip() for i in items]
    numbers = []
    for i in items:
        try:
            numbers.append(int(i.get("page", i.get("page_number", 0))))
        except (TypeError, ValueError):
            numbers.append(0)

    if numbers and all(1 <= n <= len(pages) for n in numbers) and len(set(numbers)) == len(numbers):
        mapped = {pages[n - 1]: t for n, t in zip(numbers, texts)}
    elif numbers and all(n in pages for n in numbers) and len(set(numbers)) == len(numbers):
        mapped = dict(zip(numbers, texts))  # the model used the original page numbers
    else:
        mapped = {p: t for p, t in zip(pages, texts)}  # fall back to order
    return {p: t for p, t in mapped.items() if t}


async def ensure_ocr(file_path: str) -> int:
    """OCR any scanned pages of a PDF that haven't been read yet. Returns how many pages were read."""
    todo = await asyncio.to_thread(pages_needing_ocr, file_path)
    if not todo:
        return 0
    if not get_api_key():
        raise OcrError("This file needs OCR (it has scanned pages), but GOOGLE_API_KEY isn't set in backend/.env.")

    semaphore = asyncio.Semaphore(CONCURRENCY)
    errors: list[str] = []

    async def run(batch: list[int]) -> dict[int, str]:
        async with semaphore:
            try:
                return await _ocr_batch(file_path, batch)
            except Exception as e:  # one bad batch should not lose the others
                print(f"[OCR] Pages {batch} failed (model={OCR_MODEL}): {e}")
                errors.append(str(e))
                return {}

    results = await asyncio.gather(*(run(b) for b in _batches(todo, PAGES_PER_REQUEST)))
    merged = load_ocr(file_path)
    for r in results:
        merged.update(r)
    sidecar_path(file_path).write_text(json.dumps({str(k): v for k, v in merged.items()}), encoding="utf-8")
    read = sum(len(r) for r in results)
    print(f"[OCR] Read {read} scanned page(s) from {Path(file_path).name}")
    if read == 0 and errors:
        raise OcrError(_explain(errors[0]))
    if read == 0:
        raise OcrError(
            f"The model '{OCR_MODEL}' returned no text for the scanned pages. "
            "Try OCR_MODEL=gemini-3.8-flash in backend/.env (restart the backend), or a clearer scan."
        )
    return read


def _explain(error: str) -> str:
    """Turn an API error into a sentence a student can act on."""
    low = error.lower()
    if "429" in low or "resource_exhausted" in low or "quota" in low:
        return "OCR hit the Gemini free-tier limit. Wait a few minutes and try again."
    if "404" in low or "not found" in low or "not supported" in low:
        return f"The model '{OCR_MODEL}' can't read PDFs. Set OCR_MODEL=gemini-3.8-flash in backend/.env and restart the backend."
    if "401" in low or "403" in low or "api key" in low or "permission" in low:
        return "Gemini rejected the API key. Check GOOGLE_API_KEY in backend/.env."
    return f"OCR failed: {error[:200]}"


def convert_file(file_path: str) -> str:
    """Fast, synchronous preparation of any upload (run it in a thread):
    1. detect the real type from the contents and fix the extension,
    2. turn images and picture-only slide decks into PDFs (and old Office files, via LibreOffice).
    Raises UnsupportedFile with a helpful message if the file can't be read at all."""
    from app.utils.file_types import normalize_file

    file_path = normalize_file(file_path)
    suffix = Path(file_path).suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        file_path = image_to_pdf(file_path)
    elif suffix == ".pptx":
        file_path = picture_slides_to_pdf(file_path) or file_path
    return file_path


async def prepare_file(file_path: str) -> str:
    """Make any uploaded file ready for text extraction: fix its type, convert it if needed, and
    read scanned pages with OCR. Returns the (possibly new) file path."""
    file_path = await asyncio.to_thread(convert_file, file_path)
    await ensure_ocr(file_path)  # raises OcrError if OCR was needed and failed completely
    return file_path
