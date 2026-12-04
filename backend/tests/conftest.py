import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch):
    """Tests never call the real Gemini API."""
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
