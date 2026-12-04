import asyncio

import pytest

import app.llm_client as llm

BUSY = RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand.")
QUOTA = RuntimeError("429 RESOURCE_EXHAUSTED. You exceeded your current quota.")
GONE = RuntimeError("404 NOT_FOUND. models/x is not found")
BAD = RuntimeError("400 INVALID_ARGUMENT. Request contains an invalid argument.")


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    async def instant(_):
        return None

    monkeypatch.setattr(llm.asyncio, "sleep", instant)
    monkeypatch.setattr(llm, "FALLBACK_MODELS", ["backup-a", "backup-b"])


def script(monkeypatch, outcomes):
    """outcomes: model -> list of results/exceptions, consumed one call at a time."""
    calls = []

    async def fake_call(model, contents, config, key):
        calls.append(model)
        result = outcomes[model].pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(llm, "_call", fake_call)
    return calls


def run(**kwargs):
    return asyncio.run(llm.generate("hi", model="main", api_key="k", **kwargs))


def test_busy_model_is_retried_then_succeeds(monkeypatch):
    calls = script(monkeypatch, {"main": [BUSY, BUSY, "ok"]})
    assert run() == "ok" and calls == ["main", "main", "main"]


def test_switches_to_a_backup_when_the_main_model_stays_busy(monkeypatch):
    calls = script(monkeypatch, {"main": [BUSY, BUSY, BUSY], "backup-a": ["from backup"]})
    assert run() == "from backup" and calls == ["main"] * 3 + ["backup-a"]


def test_quota_moves_on_quickly(monkeypatch):
    calls = script(monkeypatch, {"main": [QUOTA, QUOTA], "backup-a": ["ok"]})
    assert run() == "ok" and calls == ["main", "main", "backup-a"]


def test_missing_model_is_skipped_immediately(monkeypatch):
    calls = script(monkeypatch, {"main": [GONE], "backup-a": [GONE], "backup-b": ["ok"]})
    assert run() == "ok" and calls == ["main", "backup-a", "backup-b"]


def test_bad_requests_are_not_retried(monkeypatch):
    calls = script(monkeypatch, {"main": [BAD]})
    with pytest.raises(RuntimeError, match="INVALID_ARGUMENT"):
        run()
    assert calls == ["main"]


def test_gives_up_with_the_last_error_when_everything_is_busy(monkeypatch):
    script(monkeypatch, {m: [BUSY] * 3 for m in ("main", "backup-a", "backup-b")})
    with pytest.raises(RuntimeError, match="503"):
        run()


def test_fallbacks_can_be_turned_off(monkeypatch):
    calls = script(monkeypatch, {"main": [GONE]})
    with pytest.raises(RuntimeError):
        run(fallbacks=False)
    assert calls == ["main"]


@pytest.mark.parametrize(
    "error, phrase",
    [(BUSY, "very busy"), (QUOTA, "free Gemini limit"), (GONE, "GEMINI_MODEL"), (RuntimeError("403 API key not valid"), "API key")],
)
def test_friendly_messages(error, phrase):
    assert phrase in llm.friendly_error(error)
