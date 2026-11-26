"""API response models for meetings."""

import re
import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field


class MeetingCreated(BaseModel):
    id: uuid.UUID
    status: str


class UploadRequest(BaseModel):
    """DD-02: details of an audio or video meeting; the file itself goes straight to storage."""

    title: str = Field(min_length=1, max_length=120)
    meeting_date: date
    consent: bool = False
    participants: list[str] = Field(default_factory=list, max_length=20)
    terms: list[str] = Field(default_factory=list, max_length=200)
    filename: str = Field(min_length=1, max_length=255)
    content_type: str | None = Field(default=None, max_length=100)
    size_bytes: int = Field(ge=0)
    workspace_id: uuid.UUID | None = None  # TEAM-03
    source_type: Literal["audio", "video"] = "audio"
    template: str = Field(default="general", max_length=64)
    series_id: uuid.UUID | None = None


class UploadTicket(BaseModel):
    id: uuid.UUID
    upload_url: str  # absolute, or relative to the web origin (local stack)
    expires_in: int


class MeetingSummary(BaseModel):
    id: uuid.UUID
    title: str
    meeting_date: date
    status: str
    source_type: str
    duration_seconds: int | None
    open_tasks: int
    created_at: datetime
    snippet: str | None = None  # HIS-03: matching text, hits wrapped in ⟦ ⟧ (plain text)
    workspace_id: uuid.UUID | None = None  # TEAM-03
    is_sample: bool = False  # ENG-04
    template: str = "general"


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
    edited_sections: list[str] = []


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
    owner_user_id: uuid.UUID | None = None  # TEAM-04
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
    speaker_names: dict[str, str] = {}
    workspace_id: uuid.UUID | None = None  # TEAM-03
    workspace_name: str | None = None
    is_owner: bool = True  # members of the workspace see the meeting read-only
    can_delete: bool = True
    is_sample: bool = False  # ENG-04
    template: str = "general"
    series_id: uuid.UUID | None = None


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
    speaker_label: str | None = None  # STT-04: the label before renaming
    original_text: str = ""  # REV-05: the text as transcribed or uploaded
    edited: bool = False


class MeetingPatch(BaseModel):
    """ING-01 / STT-04: rename the meeting or its speakers. speaker_names maps a speaker label
    from the transcript (e.g. "Speaker A") to a name; an empty name removes the mapping."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    speaker_names: dict[str, Annotated[str, Field(max_length=60)]] | None = Field(
        default=None, max_length=50
    )
    workspace_id: uuid.UUID | None = None  # TEAM-03: move a personal meeting into a workspace


class SegmentEdit(BaseModel):
    idx: int = Field(ge=0)
    text: str = Field(min_length=1, max_length=5000)


class TranscriptPatch(BaseModel):
    """REV-05: new text for some segments. The original text is always kept."""

    segments: list[SegmentEdit] = Field(min_length=1, max_length=2000)


class Transcript(BaseModel):
    segments: list[SegmentOut]


class ActionItemCreate(BaseModel):
    task_text: str = Field(min_length=1, max_length=300)
    owner: str | None = Field(default=None, max_length=100)
    due_date: date | None = None
    status: Literal["pending", "in_progress", "completed"] = "pending"


class ActionItemPatch(BaseModel):
    """Any provided field is applied. Editing a field marks the item user-edited and reviewed
    (FSD S-06); `confirmed` alone confirms it without counting as an edit."""

    task_text: str | None = Field(default=None, min_length=1, max_length=300)
    owner: str | None = Field(default=None, max_length=100)
    due_date: date | None = None
    status: Literal["pending", "in_progress", "completed"] | None = None
    confirmed: bool | None = None
    owner_user_id: uuid.UUID | None = None  # TEAM-04 (meeting owner only; a workspace member)


Point = Annotated[str, Field(min_length=1, max_length=400)]


class TopicIn(BaseModel):
    topic: str = Field(min_length=1, max_length=150)
    points: list[Point] = Field(min_length=1, max_length=5)


class AnalysisPatch(BaseModel):
    """REV-02: any provided section replaces the current one and is marked edited. Same bounds
    as the AI output schema."""

    overview: str | None = Field(default=None, min_length=1, max_length=3000)
    key_points: list[TopicIn] | None = Field(default=None, max_length=10)
    open_questions: list[Point] | None = Field(default=None, max_length=30)


class DecisionCreate(BaseModel):
    decision_text: str = Field(min_length=1, max_length=400)


class DecisionPatch(BaseModel):
    decision_text: str | None = Field(default=None, min_length=1, max_length=400)
    confirmed: bool | None = None


class TaskOut(ActionItemOut):
    meeting_id: uuid.UUID
    meeting_title: str
    meeting_date: date
    # S-08: why the task is the viewer's: linked to their account, or the owner name matches theirs
    assignment: Literal["linked", "name"] | None = None


class TaskList(BaseModel):
    items: list[TaskOut]


class TaskExportRequest(BaseModel):
    platform: Literal["github", "linear", "jira", "markdown"] = "markdown"
    task_ids: list[uuid.UUID] | None = None


class TaskExportItem(BaseModel):
    title: str
    body: str
    labels: list[str] = []
    assignee: str | None = None
    due_date: str | None = None


class TaskExportResponse(BaseModel):
    platform: str
    items: list[TaskExportItem]
    raw_markdown: str


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class FollowUpEmailRequest(BaseModel):
    send_email: bool = False
    recipients: list[Annotated[str, Field(max_length=254, pattern=EMAIL_RE.pattern)]] | None = (
        Field(default=None, max_length=20)
    )


class FollowUpEmailResponse(BaseModel):
    """Plain text only: the app renders it as text (CLAUDE.md rule 4)."""

    subject: str
    body_text: str
    recipients: list[str]
    sent: bool = False
