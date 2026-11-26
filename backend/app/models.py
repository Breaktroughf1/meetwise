"""ORM mappings for the tables in supabase/migrations (schema is owned by the migrations)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

MEETING_STATUS = ENUM(
    "draft",
    "uploaded",
    "transcribing",
    "analyzing",
    "completed",
    "failed",
    name="meeting_status",
    create_type=False,
)
SOURCE_TYPE = ENUM(
    "audio", "video", "transcript_file", "pasted_text", name="source_type", create_type=False
)
TASK_STATUS = ENUM("pending", "in_progress", "completed", name="task_status", create_type=False)
CONFIDENCE = ENUM("high", "medium", "low", name="confidence", create_type=False)


class Base(DeclarativeBase):
    # All timestamp columns are timestamptz.
    type_annotation_map: ClassVar[dict[Any, Any]] = {datetime: DateTime(timezone=True)}


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID]
    title: Mapped[str]
    meeting_date: Mapped[date]
    participants: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    vocabulary: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)  # STT-05 terms
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("workspaces.id"))  # TEAM-03
    template: Mapped[str] = mapped_column(default="general")
    series_id: Mapped[uuid.UUID | None] = mapped_column(default=None)
    is_sample: Mapped[bool] = mapped_column(default=False)  # ENG-04
    source_type: Mapped[str] = mapped_column(SOURCE_TYPE)
    file_path: Mapped[str | None]
    original_filename: Mapped[str | None]
    file_size_bytes: Mapped[int | None]
    duration_seconds: Mapped[int | None]
    status: Mapped[str] = mapped_column(MEETING_STATUS, default="draft")
    error_stage: Mapped[str | None]
    error_code: Mapped[str | None]
    attempts: Mapped[int] = mapped_column(default=0)
    consent_confirmed_at: Mapped[datetime]
    speaker_names: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    stt_job_id: Mapped[str | None]
    processed_at: Mapped[datetime | None]
    audio_deleted_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())

    segments: Mapped[list["TranscriptSegment"]] = relationship(
        order_by="TranscriptSegment.idx", lazy="raise", passive_deletes=True
    )


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[int] = mapped_column(primary_key=True)
    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    idx: Mapped[int]
    start_ms: Mapped[int | None]
    end_ms: Mapped[int | None]
    speaker: Mapped[str | None]
    text: Mapped[str]
    original_text: Mapped[str]


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    overview: Mapped[str]
    key_points: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    open_questions: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    provider: Mapped[str]
    model: Mapped[str]
    prompt_version: Mapped[str]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    cost_usd: Mapped[Decimal | None]
    is_current: Mapped[bool] = mapped_column(default=True)
    edited_sections: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)  # REV-02
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    decision_text: Mapped[str]
    evidence: Mapped[str | None]
    segment_idx: Mapped[int | None]
    needs_review: Mapped[bool] = mapped_column(default=False)
    confirmed: Mapped[bool] = mapped_column(default=False)
    edited_by_user: Mapped[bool] = mapped_column(default=False)
    source: Mapped[str] = mapped_column(default="ai")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    task_text: Mapped[str]
    owner: Mapped[str | None]
    owner_user_id: Mapped[uuid.UUID | None]  # TEAM-04: owner linked to a workspace member
    due_date: Mapped[date | None]
    due_date_text: Mapped[str | None]
    status: Mapped[str] = mapped_column(TASK_STATUS, default="pending")
    evidence: Mapped[str | None]
    segment_idx: Mapped[int | None]
    confidence: Mapped[str] = mapped_column(CONFIDENCE, default="medium")
    needs_review: Mapped[bool] = mapped_column(default=False)
    confirmed: Mapped[bool] = mapped_column(default=False)
    edited_by_user: Mapped[bool] = mapped_column(default=False)
    source: Mapped[str] = mapped_column(default="ai")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Job(Base):
    """Processing queue (ADR-006). `locked_at` is the worker's lease, renewed by a heartbeat."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    type: Mapped[str]
    state: Mapped[str] = mapped_column(default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    run_after: Mapped[datetime] = mapped_column(server_default=func.now())
    locked_at: Mapped[datetime | None]
    last_error: Mapped[str | None]
    stt_job_id: Mapped[str | None]
    stt_minutes: Mapped[Decimal | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class DeletionLog(Base):
    __tablename__ = "deletion_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID | None]
    meeting_id: Mapped[uuid.UUID | None]
    reason: Mapped[str | None]
    deleted_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Workspace(Base):
    """TEAM-01. Created through public.create_workspace (creator becomes admin)."""

    __tablename__ = "workspaces"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str]
    created_by: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    role: Mapped[str]
    joined_at: Mapped[datetime] = mapped_column(server_default=func.now())


class WorkspaceInvite(Base):
    """Only a SHA-256 hash of the invitation token is stored."""

    __tablename__ = "workspace_invites"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"))
    email: Mapped[str]
    token_hash: Mapped[str]
    invited_by: Mapped[uuid.UUID | None]
    expires_at: Mapped[datetime]
    accepted_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class MeetingTemplate(Base):
    """User-defined custom meeting extraction templates (full CRUD + prompt focus)."""

    __tablename__ = "meeting_templates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID]
    slug: Mapped[str]
    name: Mapped[str]
    description: Mapped[str] = mapped_column(default="")
    instructions: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
