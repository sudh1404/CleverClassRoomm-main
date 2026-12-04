import pytest
from pydantic import ValidationError

from app.agents.quiz_agent import _validate_and_repair_questions
from app.schemas.llm_outputs import (
    CodeBreakdown,
    QuizQuestionOut,
    TheoryBreakdown,
    code_score,
    parse_json_reply,
    theory_score,
)


def q(text="What is a stack", options=("LIFO", "FIFO", "Random", "Sorted"), idx=0, **extra):
    return {"text": text, "options": list(options), "correct_option_index": idx, **extra}


def test_valid_question_is_cleaned():
    out = QuizQuestionOut.model_validate(q(text="  What   is a stack "))
    assert out.text == "What is a stack?"
    assert out.explanation == "Correct answer is LIFO"


@pytest.mark.parametrize(
    "bad",
    [
        q(options=("A", "B", "C")),                      # wrong option count
        q(options=("A", "a", "B", "C")),                 # duplicate options
        q(options=("A", "B", "C", "All of the above")),  # banned option
        q(idx=4),                                        # index out of range
        q(options=("A", "", "B", "C")),                  # empty option
    ],
)
def test_invalid_questions_are_rejected(bad):
    with pytest.raises(ValidationError):
        QuizQuestionOut.model_validate(bad)


def test_validator_removes_duplicates_and_reports_issues():
    questions, issues = _validate_and_repair_questions([q(), q(text="what is a STACK?"), q(idx=9)], expected_count=2)
    assert len(questions) == 1
    assert any("Duplicate" in i for i in issues)
    assert any("expected 2" in i for i in issues)


def test_validator_accepts_object_wrapped_list():
    questions, issues = _validate_and_repair_questions({"questions": [q()]}, expected_count=1)
    assert len(questions) == 1 and issues == []


def test_parse_json_reply_handles_code_fences():
    assert parse_json_reply('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_reply('[1, 2]') == [1, 2]


def test_code_score_is_weighted_and_anchored_to_tests():
    b = CodeBreakdown(approach=80, readability=60, structure=60, effort=100)
    assert code_score(b) == pytest.approx(0.4 * 80 + 0.2 * 60 + 0.2 * 60 + 0.2 * 100)
    # Model said approach=80, but only 2 of 10 tests pass: approach becomes (80 + 20) / 2 = 50.
    assert code_score(b, test_pass_rate=0.2) == pytest.approx(0.4 * 50 + 0.2 * 60 + 0.2 * 60 + 0.2 * 100)


def test_theory_score_is_weighted():
    assert theory_score(TheoryBreakdown(accuracy=90, coverage=70, quality=50)) == pytest.approx(36 + 21 + 15)
