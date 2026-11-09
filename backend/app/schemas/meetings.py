"""API response models for meetings."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class MeetingCreated(BaseModel):
    id: uuid.UUID
    status: str


class MeetingSummary(BaseModel):
    id: uuid.UUID
    title: str
    meeting_date: date
    status: str
    source_type: str
    duration_seconds: int | None
    open_tasks: int
    created_at: datetime


class MeetingList(BaseModel):
    items: list[MeetingSummary]


class Topic(BaseModel):
    topic: str
    points: list[str]


class AnalysisOut(BaseModel):
    overview: str
    key_points: list[Topic]
    open_questions: list[str]
    provider: str
    model: str
    prompt_version: str
    created_at: datetime


class DecisionOut(BaseModel):
    id: uuid.UUID
    decision_text: str
    evidence: str | None
    segment_idx: int | None
    start_ms: int | None
    needs_review: bool
    confirmed: bool
    edited_by_user: bool
    source: str


class ActionItemOut(BaseModel):
    id: uuid.UUID
    task_text: str
    owner: str | None
    due_date: date | None
    due_date_text: str | None
    status: Literal["pending", "in_progress", "completed"]
    evidence: str | None
    segment_idx: int | None
    start_ms: int | None
    confidence: str
    needs_review: bool
    confirmed: bool
    edited_by_user: bool
    source: str


class MeetingDetail(BaseModel):
    id: uuid.UUID
    title: str
    meeting_date: date
    participants: list[str]
    status: str
    source_type: str
    original_filename: str | None
    duration_seconds: int | None
    error_stage: str | None
    error_code: str | None
    error_message: str | None
    attempts: int
    created_at: datetime
    processed_at: datetime | None
    analysis: AnalysisOut | None
    decisions: list[DecisionOut]
    action_items: list[ActionItemOut]


class MeetingStatus(BaseModel):
    status: str
    stage: str | None
    error_code: str | None
    error_message: str | None
    progress: int
    attempts: int


class SegmentOut(BaseModel):
    idx: int
    start_ms: int | None
    end_ms: int | None
    speaker: str | None
    text: str


class Transcript(BaseModel):
    segments: list[SegmentOut]
