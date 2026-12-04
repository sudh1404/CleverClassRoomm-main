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


def clean_secret(raw: str, name: str = "") -> str:
    """Tolerate copy-paste mistakes in a pasted secret: spaces, quotes, invisible characters,
    or the whole "NAME=value" line pasted as the value."""
    value = raw or ""
    for invisible in ("\ufeff", "\u200b", "\u200c", "\u200d", "\u00a0", "\u2060"):
        value = value.replace(invisible, "")
    quotes = "\"'\u201c\u201d\u2018\u2019"
    value = value.strip().strip(quotes).strip()
    if name and value.upper().startswith(f"{name.upper()}="):
        value = value.split("=", 1)[1].strip().strip(quotes).strip()
    return value


def get_api_key() -> str:
    """Read the key at call time, so a key added to .env after import still works."""
    return clean_secret(os.getenv("GOOGLE_API_KEY", ""), "GOOGLE_API_KEY")
