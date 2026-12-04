import asyncio
import functools
import json

import evals.run_evals as ev
from tests.test_pdf_pipeline import make_pdf


class FakeEmbedder:
    """Bag-of-letters vectors: enough to exercise the eval pipeline without the API."""

    def __init__(self, *_):
        pass

    @staticmethod
    def _vec(text):
        v = [0.0] * 26
        for ch in text.lower():
            if "a" <= ch <= "z":
                v[ord(ch) - 97] += 1
        norm = sum(x * x for x in v) ** 0.5 or 1
        return [x / norm for x in v]

    async def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    async def embed_query(self, text):
        return self._vec(text)


def test_retrieval_eval_writes_a_report(tmp_path, monkeypatch):
    pdfs = []
    for i in range(3):
        p = tmp_path / f"notes{i}.pdf"
        make_pdf(str(p))
        pdfs.append(str(p))

    async def fake_generate(prompt, **kwargs):
        passage = prompt.split("Passage:")[1]
        return json.dumps({"question": " ".join(passage.split()[5:15])})

    monkeypatch.setattr(ev, "GeminiEmbedder", FakeEmbedder)
    monkeypatch.setattr(ev, "generate", fake_generate)
    monkeypatch.setattr(ev, "RESULTS", tmp_path)
    monkeypatch.setattr(ev, "chunk_pages", functools.partial(ev.chunk_pages, chunk_words=70, overlap_words=10))

    asyncio.run(ev.eval_retrieval(pdfs, samples=5, delay=0, seed=1))
    report = (tmp_path / "retrieval_latest.md").read_text()
    for mode in ("bm25", "vector", "hybrid"):
        assert f"| {mode} |" in report
