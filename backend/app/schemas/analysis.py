"""LLM output schema (docs/08 §5.1). The Gemini call is constrained to this JSON schema."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator


class Decision(BaseModel):
    decision: str = Field(max_length=400)
    evidence: str = Field(max_length=300)
    segment_idx: int | None


class ActionItem(BaseModel):
    task: str = Field(max_length=300)
    owner: str | None = Field(max_length=100)  # null unless explicitly stated
    due_date: date | None  # only explicit calendar dates; relative dates resolved in code
    due_date_text: str | None = Field(max_length=100)  # original words, e.g. "by Friday"
    evidence: str = Field(max_length=300)
    segment_idx: int | None
    confidence: Literal["high", "medium", "low"]
    needs_review: bool

    @field_validator("due_date", mode="before")
    @classmethod
    def _no_placeholder_dates(cls, v: object) -> object:
        """A placeholder such as "0000-01-01" or an impossible date is no date at all: None, so one
        bad field does not fail the whole analysis. The item still goes to review, because code
        never trusts a date the model computed (CLAUDE.md rule 3, check_analysis)."""
        if v is None or isinstance(v, date):
            return None if isinstance(v, date) and v.year < 1900 else v
        if isinstance(v, str):
            try:
                parsed = date.fromisoformat(v.strip())
            except ValueError:
                return None
            return parsed if parsed.year >= 1900 else None
        return v


# Upper bounds keep a misbehaving model from storing or rendering unbounded output; anything
# larger fails validation and goes through the repair retry (docs/08 §5.2).
Point = Annotated[str, Field(max_length=400)]
Question = Annotated[str, Field(max_length=400)]


class Topic(BaseModel):
    topic: str = Field(max_length=150)
    points: list[Point] = Field(min_length=1, max_length=5)


class MeetingAnalysis(BaseModel):
    overview: str = Field(max_length=3000)
    key_points: list[Topic] = Field(max_length=10)
    decisions: list[Decision] = Field(max_length=50)
    action_items: list[ActionItem] = Field(max_length=100)
    open_questions: list[Question] = Field(max_length=30)


class CombinedNotes(BaseModel):
    """AI-08 combine step: overview and key points for a meeting analysed in parts. Decisions,
    action items and open questions are merged in code (services/chunking.py)."""

    overview: str = Field(max_length=3000)
    key_points: list[Topic] = Field(max_length=10)
