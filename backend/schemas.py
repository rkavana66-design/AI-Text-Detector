"""
schemas.py

Pydantic models defining the API contract. Keeping these separate from
main.py makes the contract easy to read (and easy to version) without
wading through route logic.
"""

from typing import List, Tuple

from pydantic import BaseModel, Field, field_validator

MIN_ESSAY_CHARS = 50
MAX_ESSAY_CHARS = 20_000


class AnalyzeRequest(BaseModel):
    text: str = Field(..., description="Raw essay text to analyze.")

    @field_validator("text")
    @classmethod
    def validate_length(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < MIN_ESSAY_CHARS:
            raise ValueError(
                f"Essay text is too short to analyze meaningfully "
                f"(minimum {MIN_ESSAY_CHARS} characters)."
            )
        if len(stripped) > MAX_ESSAY_CHARS:
            raise ValueError(
                f"Essay text exceeds the {MAX_ESSAY_CHARS}-character limit for this prototype."
            )
        return value


class SentenceFlagOut(BaseModel):
    sentence_id: str
    paragraph_id: str
    text: str
    start: int
    end: int
    severity: str
    categories: List[str]
    reasons: List[str]


class ParagraphFlagOut(BaseModel):
    paragraph_id: str
    category: str
    reason: str
    metric: dict


class SummaryOut(BaseModel):
    total_sentences: int
    severity_distribution: dict
    proportion_medium_or_higher: float
    top_categories: List[Tuple[str, int]]
    disclaimer: str


class AnalyzeResponse(BaseModel):
    sentences: List[SentenceFlagOut]
    paragraph_flags: List[ParagraphFlagOut]
    summary: SummaryOut


class ErrorResponse(BaseModel):
    error: str
    detail: str
