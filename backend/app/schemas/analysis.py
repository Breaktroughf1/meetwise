"""LLM output schema (docs/08 §5.1). The Gemini call is constrained to this JSON schema."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Decision(BaseModel):
    decision: str = Field(max_length=400)
    evidence: str = Field(max_length=300)
    segment_idx: int | None


class ActionItem(BaseModel):
    task: str = Field(max_length=300)
    owner: str | None  # null unless explicitly stated
    due_date: date | None  # only explicit calendar dates; relative dates resolved in code
    due_date_text: str | None  # original words, e.g. "by next Friday"
    evidence: str = Field(max_length=300)
    segment_idx: int | None
    confidence: Literal["high", "medium", "low"]
    needs_review: bool


class Topic(BaseModel):
    topic: str
    points: list[str] = Field(min_length=1, max_length=5)


class MeetingAnalysis(BaseModel):
    overview: str
    key_points: list[Topic] = Field(max_length=10)
    decisions: list[Decision]
    action_items: list[ActionItem]
    open_questions: list[str]
