"""Gemini embeddings (via the google-genai SDK), normalised for cosine similarity."""
import numpy as np
from google import genai
from google.genai import types

from app.llm_config import EMBEDDING_DIM, EMBEDDING_MODEL, get_api_key

_BATCH = 100


def _normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vectors / norms


class GeminiEmbedder:
    def __init__(self, api_key: str, model: str = EMBEDDING_MODEL, dim: int = EMBEDDING_DIM):
        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.dim = dim

    async def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), _BATCH):
            batch = texts[i : i + _BATCH]
            resp = await self.client.aio.models.embed_content(
                model=self.model,
                contents=batch,
                config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=self.dim),
            )
            vectors.extend(e.values for e in resp.embeddings)
        # Gemini only pre-normalises full-size vectors, so normalise reduced ones ourselves.
        return _normalize(np.array(vectors, dtype=np.float32)).tolist()

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._embed(texts, "RETRIEVAL_DOCUMENT")

    async def embed_query(self, text: str) -> list[float]:
        return (await self._embed([text], "RETRIEVAL_QUERY"))[0]


def get_embedder() -> GeminiEmbedder | None:
    """Return an embedder, or None when no API key is set (retrieval then uses BM25 only)."""
    key = get_api_key()
    return GeminiEmbedder(key) if key else None
