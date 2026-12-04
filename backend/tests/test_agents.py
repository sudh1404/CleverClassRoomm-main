import asyncio

import pytest

import app.agents.code_grader_agent as code_grader
import app.agents.quiz_agent as quiz_agent
import app.agents.theory_grader_agent as theory_grader
from app.api.chatbot import _retrieval_query

GOOD_QUESTION = {"text": "What is a queue?", "options": ["FIFO", "LIFO", "Tree", "Graph"], "correct_option_index": 0, "explanation": "Queues are FIFO."}


def test_quiz_without_api_key_uses_fallback():
    questions, meta = asyncio.run(quiz_agent.generate_quiz_with_meta("arrays", 3))
    assert len(questions) == 3 and meta["source"] == "fallback"


def test_quiz_repair_retry_is_used_after_invalid_first_reply(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    calls = []

    async def fake_invoke(prompt, topic, n, difficulty, issues="", context=""):
        calls.append(issues)
        if len(calls) == 1:
            raise ValueError("Only 0 valid unique questions; expected 1")
        return [GOOD_QUESTION]

    monkeypatch.setattr(quiz_agent, "_invoke_quiz_llm", fake_invoke)
    questions, meta = asyncio.run(quiz_agent.generate_quiz_with_meta("queues", 1))
    assert meta["source"] == "repair" and meta["attempts"] == 2
    assert "expected 1" in calls[1]  # validation errors are fed back to the model
    assert questions == [GOOD_QUESTION]


def test_code_grader_computes_score_from_rubric_and_tests(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    async def fake_generate(prompt, **kwargs):
        assert kwargs.get("json_mode") is True
        return '{"breakdown": {"approach": 100, "readability": 50, "structure": 50, "effort": 50}, "feedback": "ok", "concepts_identified": ["math"]}'

    monkeypatch.setattr(code_grader, "generate", fake_generate)
    code = "def add(a, b):\n    return a + b if a > 0 else 0\n"
    cases = [{"args": [1, 2], "expected": 3}, {"args": [-1, -2], "expected": -3}]
    result = asyncio.run(code_grader.grade_code_submission("add numbers", code, cases))
    # approach = (100 + 50% tests) / 2 = 75 -> 0.4*75 + 0.2*50*3 = 60
    assert result["score"] == pytest.approx(60.0)
    assert result["tests"]["passed"] == 1


def test_code_grader_falls_back_to_tests_on_invalid_json(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    async def fake_generate(prompt, **kwargs):
        return "not json"

    monkeypatch.setattr(code_grader, "generate", fake_generate)
    result = asyncio.run(code_grader.grade_code_submission("add", "def add(a, b):\n    return a + b\n", [{"args": [1, 1], "expected": 2}]))
    assert result["score"] == 100.0 and "test cases only" in result["feedback"]


def test_theory_grader_rejects_out_of_range_rubric(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    async def fake_generate(prompt, **kwargs):
        return '{"breakdown": {"accuracy": 140, "coverage": 50, "quality": 50}, "feedback": "x"}'

    monkeypatch.setattr(theory_grader, "generate", fake_generate)
    result = asyncio.run(theory_grader.grade_theory_submission("essay", "text"))
    assert result["score"] == 75.0  # schema validation failed -> safe fallback, not a 140 score


def test_short_follow_ups_include_the_previous_question():
    assert _retrieval_query("explain more", ["What is TCP?"]) == "What is TCP? explain more"
    assert _retrieval_query("How does the TCP handshake work in detail?", ["x"]) == "How does the TCP handshake work in detail?"


def test_offline_answer_shows_retrieved_passages():
    from app.api.chatbot import _excerpt_answer

    sources = [{"citation": 1, "title": "eco.pdf", "page": 4, "snippet": "Demand falls as price rises"}]
    out = _excerpt_answer("Model unavailable.", sources)
    assert "[1] eco.pdf, page 4" in out and "Demand falls" in out
    assert _excerpt_answer("Model unavailable.", []) == "Model unavailable."


def test_attached_file_always_reaches_the_model():
    from app.api.chatbot import _ensure_upload_coverage
    from app.rag.retriever import Candidate, hybrid_search

    upload = [Candidate(text=f"Chapter {i} demand supply elasticity notes", metadata={"title": "eco.pdf", "page": i}) for i in range(1, 6)]
    hits = hybrid_search("help me study this pdf", upload)  # broad request: no keyword matches
    assert hits == []
    covered = _ensure_upload_coverage(hits, upload)
    assert [h.candidate.metadata["page"] for h in covered] == [1, 2, 3]  # opening of the document
    assert _ensure_upload_coverage([], []) == []
