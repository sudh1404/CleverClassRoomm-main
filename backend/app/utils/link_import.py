"""Download a document from a link: Google Docs/Slides/Sheets/Drive, web pages or direct file URLs."""
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx

MAX_BYTES = 50 * 1024 * 1024


class LinkError(ValueError):
    """The link couldn't be imported; the message says why."""


def export_url(url: str) -> str:
    """Turn a Google Docs/Slides/Sheets/Drive sharing link into a direct PDF/file download link."""
    m = re.search(r"docs\.google\.com/document/d/([\w-]+)", url)
    if m:
        return f"https://docs.google.com/document/d/{m.group(1)}/export?format=pdf"
    m = re.search(r"docs\.google\.com/presentation/d/([\w-]+)", url)
    if m:
        return f"https://docs.google.com/presentation/d/{m.group(1)}/export/pdf"
    m = re.search(r"docs\.google\.com/spreadsheets/d/([\w-]+)", url)
    if m:
        return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=pdf"
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:.*&)?id=)([\w-]+)", url)
    if m:
        return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    return url


def is_google(url: str) -> bool:
    host = urlparse(url).netloc
    return host.endswith("docs.google.com") or host.endswith("drive.google.com")


def title_from(url: str, headers: httpx.Headers) -> str:
    cd = headers.get("content-disposition", "")
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)"?', cd)
    if m:
        return Path(unquote(m.group(1))).stem
    path = Path(unquote(urlparse(url).path))
    return path.stem or urlparse(url).netloc


async def download(url: str, dest_without_ext: Path) -> tuple[Path, str]:
    """Download to dest (the real type is detected later from the contents). Returns (path, title)."""
    if not re.match(r"^https?://", url.strip(), re.I):
        raise LinkError("Paste a full link starting with http:// or https://")
    target = export_url(url.strip())
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=60, headers={"User-Agent": "Mozilla/5.0"}) as client:
            async with client.stream("GET", target) as resp:
                if resp.status_code in (401, 403, 404):
                    raise LinkError(_private_hint(url) if is_google(url) else f"The link returned {resp.status_code}.")
                resp.raise_for_status()
                content_type = resp.headers.get("content-type", "")
                if is_google(url) and "text/html" in content_type:
                    raise LinkError(_private_hint(url))  # Google shows a sign-in page for private files
                data = bytearray()
                async for chunk in resp.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > MAX_BYTES:
                        raise LinkError("That file is larger than 50 MB.")
                title = title_from(str(resp.url), resp.headers)
    except httpx.HTTPError as e:
        raise LinkError(f"Couldn't download the link: {e}") from e

    ext = ".html" if "text/html" in content_type else ""
    path = dest_without_ext.with_suffix(ext) if ext else dest_without_ext
    path.write_bytes(bytes(data))
    if ext == ".html":
        m = re.search(rb"<title[^>]*>(.*?)</title>", bytes(data[:200_000]), re.I | re.S)
        if m:
            title = re.sub(r"\s+", " ", m.group(1).decode("utf-8", "ignore")).strip()[:120] or title
    return path, title


def _private_hint(url: str) -> str:
    return (
        "This Google file isn't public. In Google Docs/Drive, click Share → General access → "
        "'Anyone with the link' (Viewer), then paste the link again. Or download it and upload the file."
    )
