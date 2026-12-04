"""One small async wrapper around the google-genai SDK, shared by every agent.

Gemini sometimes answers 503 "high demand" or 429 "quota exceeded". Instead of failing, every call
retries with backoff and then moves on to the backup models in FALLBACK_MODELS.
"""
import asyncio
import random
from typing import Optional

from google import genai
from google.genai import types

from app.llm_config import FALLBACK_MODELS, GEMINI_MODEL, get_api_key

RETRY_DELAYS = (2.0, 5.0)  # seconds to wait before the 2nd and 3rd attempt on the same model
_TEMPORARY = ("503", "unavailable", "overloaded", "high demand", "500", "internal", "deadline", "timeout", "timed out")
_QUOTA = ("429", "resource_exhausted", "quota", "rate limit")
_MISSING = ("404", "not_found", "not found", "is not supported")


def _kind(error: Exception) -> str:
    msg = str(error).lower()
    if any(k in msg for k in _MISSING):
        return "missing"
    if any(k in msg for k in _QUOTA):
        return "quota"
    if any(k in msg for k in _TEMPORARY):
        return "temporary"
    return "fatal"


async def _call(model: str, contents, config, api_key: str) -> str:
    client = genai.Client(api_key=api_key)
    response = await client.aio.models.generate_content(model=model, contents=contents, config=config)
    return response.text or ""


async def generate(
    prompt: str,
    *,
    parts: Optional[list] = None,
    api_key: Optional[str] = None,
    json_mode: bool = False,
    schema: Optional[type] = None,
    temperature: float = 0.4,
    max_output_tokens: Optional[int] = None,
    model: str = GEMINI_MODEL,
    fallbacks: bool = True,
) -> str:
    """Generate text (or JSON, with json_mode=True) and return the reply text.

    `parts` adds files before the prompt, e.g. [types.Part.from_bytes(data=pdf, mime_type="application/pdf")].
    Busy or rate-limited models are retried, then the backup models are tried in order.
    """
    config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        response_mime_type="application/json" if (json_mode or schema) else None,
        response_schema=schema,  # a Pydantic model: Gemini must return exactly this JSON shape
    )
    contents = [*parts, prompt] if parts else prompt
    key = api_key or get_api_key()

    models = [model] + ([m for m in FALLBACK_MODELS if m != model] if fallbacks else [])
    last_error: Optional[Exception] = None
    for i, current in enumerate(models):
        attempts = 1 + len(RETRY_DELAYS)
        for attempt in range(attempts):
            try:
                reply = await _call(current, contents, config, key)
                if i > 0:
                    print(f"[LLM] Answered by backup model {current} (main model {model} was unavailable)")
                return reply
            except Exception as e:
                last_error = e
                kind = _kind(e)
                if kind == "fatal":
                    raise  # e.g. a bad request or a bad API key: retrying won't help
                if kind == "missing" or (kind == "quota" and attempt >= 1):
                    break  # this model can't help right now: go to the next one
                if attempt < attempts - 1:
                    delay = RETRY_DELAYS[attempt] + random.uniform(0, 1)
                    print(f"[LLM] {current} is busy ({str(e)[:80]}); retrying in {delay:.0f}s")
                    await asyncio.sleep(delay)
    raise last_error if last_error else RuntimeError("No model available")


def friendly_error(error: Exception) -> str:
    """A sentence a student can act on, instead of a raw API error."""
    kind = _kind(error)
    if kind == "temporary":
        return "Gemini is very busy right now. Please try again in a minute."
    if kind == "quota":
        return "The free Gemini limit has been reached for now. Please try again in a few minutes."
    if kind == "missing":
        return "The AI model set in backend/.env isn't available. Check GEMINI_MODEL."
    msg = str(error)
    if "api key" in msg.lower() or "401" in msg or "403" in msg:
        return "Gemini rejected the API key. Check GOOGLE_API_KEY (backend/.env locally, or Environment on Render)."
    return msg[:300]
