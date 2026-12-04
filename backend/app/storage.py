"""Uploaded files: kept on local disk for speed, with a copy in MongoDB (GridFS) as the source of truth.

Free hosts such as Render wipe the local disk on every restart or spin-down. Every saved file is
therefore also stored in MongoDB, and ensure_local() restores it to disk the next time it's needed.
Locally (and in tests) this is invisible: files are simply found on disk.
"""
import os
from pathlib import Path
from typing import Optional

from gridfs import AsyncGridFSBucket
from gridfs.errors import NoFile

BACKEND_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
LEGACY_UPLOAD_DIR = BACKEND_DIR.parent / "uploads"

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

_bucket: Optional[AsyncGridFSBucket] = None


def init_storage(database) -> None:
    """Called once at startup with the Mongo database."""
    global _bucket
    _bucket = AsyncGridFSBucket(database, bucket_name="files")


def _name(path_or_name) -> str:
    return Path(str(path_or_name)).name


def _sidecar(name: str) -> str:
    return f"{name}.ocr.json"  # OCR text cached next to a file (see app/utils/ocr.py)


async def persist(path_or_name) -> None:
    """Copy a local upload (and its OCR cache, if any) into MongoDB."""
    if _bucket is None:
        return
    name = _name(path_or_name)
    for candidate in (name, _sidecar(name)):
        local = UPLOAD_DIR / candidate
        if not local.is_file():
            continue
        await _delete_named(candidate)
        with open(local, "rb") as f:
            await _bucket.upload_from_stream(candidate, f)


async def ensure_local(path_or_name) -> Optional[Path]:
    """Return the file on disk, restoring it (and its OCR cache) from MongoDB if the disk was wiped."""
    given = Path(str(path_or_name))
    if given.is_absolute() and given.is_file():
        return given
    name = _name(path_or_name)
    for folder in (UPLOAD_DIR, LEGACY_UPLOAD_DIR):
        if (folder / name).is_file():
            return folder / name
    if _bucket is None:
        return None
    restored = None
    for candidate in (name, _sidecar(name)):
        try:
            stream = await _bucket.open_download_stream_by_name(candidate)
        except NoFile:
            continue
        data = await stream.read()
        (UPLOAD_DIR / candidate).write_bytes(data)
        if candidate == name:
            restored = UPLOAD_DIR / name
    return restored


async def remove(path_or_name) -> None:
    """Delete a file (and its OCR cache) from disk and MongoDB."""
    name = _name(path_or_name)
    for candidate in (name, _sidecar(name)):
        (UPLOAD_DIR / candidate).unlink(missing_ok=True)
        await _delete_named(candidate)


async def _delete_named(name: str) -> None:
    if _bucket is None:
        return
    async for f in _bucket.find({"filename": name}):
        await _bucket.delete(f._id)
