"""Pydantic schemas for every structured LLM output.

The model is asked for JSON (Gemini JSON mode) and the reply is validated against these
schemas. Final grades are computed here in code from the rubric scores, rather than trusting
the model to do the weighted arithmetic.
"""
import json
import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class QuizQuestionOut(BaseModel):
    text: str = Field(min_length=5)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_option_index: int = Field(ge=0, le=3)
    explanation: str = ""

    @field_validator("text")
    @classmethod
    def _clean_text(cls, v: str) -> str:
        v = re.sub(r"\s+", " ", v).strip()
        return v if v.endswith("?") else f"{v}?"

    @field_validator("options")
    @classmethod
    def _clean_options(cls, v: list[str]) -> list[str]:
        cleaned = [re.sub(r"\s+", " ", str(o)).strip() for o in v]
        if any(not o for o in cleaned):
            raise ValueError("empty option")
        if len({o.lower() for o in cleaned}) != 4:
            raise ValueError("options are not unique")
        if any(p in o.lower() for o in cleaned for p in ("all of the above", "none of the above")):
            raise ValueError("'all/none of the above' options are not allowed")
        return cleaned

    @model_validator(mode="after")
    def _default_explanation(self):
        if not self.explanation.strip():
            self.explanation = f"Correct answer is {self.options[self.correct_option_index]}"
        return self


class CodeBreakdown(BaseModel):
    approach: float = Field(ge=0, le=100)
    readability: float = Field(ge=0, le=100)
    structure: float = Field(ge=0, le=100)
    effort: float = Field(ge=0, le=100)


class CodeGradeOut(BaseModel):
    breakdown: CodeBreakdown
    feedback: str
    concepts_identified: list[str] = []
    complexity: Optional[str] = None


class TheoryBreakdown(BaseModel):
    accuracy: float = Field(ge=0, le=100)
    coverage: float = Field(ge=0, le=100)
    quality: float = Field(ge=0, le=100)


class TheoryGradeOut(BaseModel):
    breakdown: TheoryBreakdown
    feedback: str
    concepts_identified: list[str] = []


class SummarySection(BaseModel):
    heading: str
    points: list[str] = Field(min_length=1)
    pages: list[int] = []


class KeyTerm(BaseModel):
    term: str
    definition: str


class DocSummaryOut(BaseModel):
    title: str
    overview: str
    sections: list[SummarySection] = Field(min_length=1)
    key_terms: list[KeyTerm] = []


class FlashcardOut(BaseModel):
    front: str = Field(min_length=2)
    back: str = Field(min_length=1)
    page: Optional[int] = None


class FlashcardsOut(BaseModel):
    cards: list[FlashcardOut] = Field(min_length=1)


CODE_WEIGHTS = {"approach": 0.4, "readability": 0.2, "structure": 0.2, "effort": 0.2}
THEORY_WEIGHTS = {"accuracy": 0.4, "coverage": 0.3, "quality": 0.3}


def code_score(breakdown: CodeBreakdown, test_pass_rate: Optional[float] = None) -> float:
    """Weighted code grade. When test cases ran, 'approach' is half model judgement and
    half the real test pass rate, so the grade is anchored to whether the code works."""
    approach = breakdown.approach
    if test_pass_rate is not None:
        approach = 0.5 * approach + 0.5 * (test_pass_rate * 100)
    parts = {**breakdown.model_dump(), "approach": approach}
    return round(sum(parts[k] * w for k, w in CODE_WEIGHTS.items()), 1)


def theory_score(breakdown: TheoryBreakdown) -> float:
    return round(sum(getattr(breakdown, k) * w for k, w in THEORY_WEIGHTS.items()), 1)


def parse_json_reply(text: str):
    """Parse a model reply that should be JSON, tolerating ```json fences."""
    cleaned = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    return json.loads(cleaned)
