"""Central model configuration, so every agent uses the same Gemini models.

Override any of these in backend/.env.
"""
import os

# Chat / generation model used by every agent.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")

# Backup models, tried in order when the main one is overloaded (503), rate-limited (429) or
# unavailable (404). Each model has its own free-tier quota, so a backup is usually free.
FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("FALLBACK_MODELS", "gemini-3.1-flash-lite,gemini-3.8-flash,gemini-2.5-flash").split(",")
    if m.strip()
]

# Model used to read scanned pages and images (OCR). Any Gemini model that accepts PDFs works.
OCR_MODEL = os.getenv("OCR_MODEL", GEMINI_MODEL)

# Embedding model used by the RAG tutor.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))


def get_api_key() -> str:
    """Read the key at call time, so a key added to .env after import still works."""
    return os.getenv("GOOGLE_API_KEY", "").strip()
