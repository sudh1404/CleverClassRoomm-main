"""Uploads survive the host wiping its disk (as free hosts like Render do on every restart)."""
import asyncio

import pytest
from gridfs.errors import NoFile

import app.storage as storage


class FakeFile:
    def __init__(self, _id, filename, data):
        self._id, self.filename, self.data = _id, filename, data

    async def read(self):
        return self.data


class FakeBucket:
    """The four GridFS calls storage.py uses, kept in memory."""

    def __init__(self):
        self.files = {}
        self.next_id = 0

    async def upload_from_stream(self, filename, stream):
        self.next_id += 1
        self.files[self.next_id] = FakeFile(self.next_id, filename, stream.read())

    async def open_download_stream_by_name(self, filename):
        for f in self.files.values():
            if f.filename == filename:
                return f
        raise NoFile(filename)

    def find(self, query):
        matches = [f for f in self.files.values() if f.filename == query["filename"]]

        async def gen():
            for f in matches:
                yield f

        return gen()

    async def delete(self, _id):
        del self.files[_id]


@pytest.fixture
def store(tmp_path, monkeypatch):
    bucket = FakeBucket()
    monkeypatch.setattr(storage, "_bucket", bucket)
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(storage, "LEGACY_UPLOAD_DIR", tmp_path / "legacy")
    return bucket, tmp_path


def test_files_and_ocr_text_are_restored_after_the_disk_is_wiped(store):
    bucket, folder = store
    (folder / "notes.pdf").write_bytes(b"%PDF-1.7 notes")
    (folder / "notes.pdf.ocr.json").write_text('{"2": "scanned page"}')
    asyncio.run(storage.persist(folder / "notes.pdf"))

    for f in folder.iterdir():  # the host restarts and the disk is empty
        f.unlink()

    restored = asyncio.run(storage.ensure_local("notes.pdf"))
    assert restored == folder / "notes.pdf" and restored.read_bytes() == b"%PDF-1.7 notes"
    assert (folder / "notes.pdf.ocr.json").read_text() == '{"2": "scanned page"}'


def test_persisting_twice_keeps_one_copy(store):
    bucket, folder = store
    (folder / "a.txt").write_text("v1")
    asyncio.run(storage.persist("a.txt"))
    (folder / "a.txt").write_text("v2")
    asyncio.run(storage.persist("a.txt"))
    assert [f.data for f in bucket.files.values()] == [b"v2"]


def test_remove_deletes_everywhere(store):
    bucket, folder = store
    (folder / "b.pdf").write_bytes(b"x")
    asyncio.run(storage.persist("b.pdf"))
    asyncio.run(storage.remove("b.pdf"))
    assert not (folder / "b.pdf").exists() and bucket.files == {}
    assert asyncio.run(storage.ensure_local("b.pdf")) is None


def test_works_without_a_database(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_bucket", None)
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path)
    (tmp_path / "c.txt").write_text("local only")
    asyncio.run(storage.persist("c.txt"))  # no-op
    assert asyncio.run(storage.ensure_local("c.txt")) == tmp_path / "c.txt"
    assert asyncio.run(storage.ensure_local("missing.txt")) is None
