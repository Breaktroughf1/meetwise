"""ENG-04 sample meeting: a fixed role-play transcript (our own script, no real people) with notes
from the canned demo output, run through the same pipeline checks as any meeting (evidence
verification, owner and date rules, BR-xx). No AI provider is called and nothing is billed.

One sample per user (unique index); asking again returns the existing one. It is an ordinary
meeting the user owns: they can edit, export or delete it. Tasks in it never trigger reminders.
"""

import uuid
from datetime import UTC, date, datetime
from importlib import resources

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Meeting, TranscriptSegment
from app.services.analysis_pipeline import run_analysis
from app.services.processing import persist_analysis
from app.services.prompts import PromptSegment
from app.services.providers.fake import FakeLLMProvider
from app.services.transcript_text import parse_transcript_text

TITLE = "Sample: Capstone sprint planning"
MEETING_DATE = date(2026, 11, 10)  # the script's meeting date (a Tuesday); due dates follow it
PARTICIPANTS = ["Priya", "Ravi", "Anita"]


def sample_transcript() -> str:
    return resources.files("app.samples").joinpath("sprint-planning.txt").read_text("utf-8")


async def existing_sample(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID | None:
    return await session.scalar(
        select(Meeting.id).where(Meeting.user_id == user_id, Meeting.is_sample.is_(True))
    )


async def create_sample(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    """Inserts the meeting and transcript in the caller's (RLS) session; the caller commits,
    then calls `analyze_sample`."""
    meeting_id = uuid.uuid4()
    segments = parse_transcript_text(sample_transcript())
    await session.execute(
        insert(Meeting).values(
            id=meeting_id,
            user_id=user_id,
            title=TITLE,
            meeting_date=MEETING_DATE,
            participants=PARTICIPANTS,
            source_type="pasted_text",
            status="analyzing",
            consent_confirmed_at=datetime.now(UTC),  # fictional script: nobody to ask
            is_sample=True,
        )
    )
    await session.execute(
        insert(TranscriptSegment),
        [
            {
                "meeting_id": meeting_id,
                "idx": s.idx,
                "start_ms": s.start_ms,
                "end_ms": s.end_ms,
                "speaker": s.speaker,
                "text": s.text,
                "original_text": s.text,
            }
            for s in segments
        ],
    )
    return meeting_id


async def analyze_sample(meeting_id: uuid.UUID) -> None:
    segments = [
        PromptSegment(s.idx, s.start_ms, s.speaker, s.text)
        for s in parse_transcript_text(sample_transcript())
    ]
    outcome = await run_analysis(
        FakeLLMProvider(),
        title=TITLE,
        meeting_date=MEETING_DATE,
        participants=PARTICIPANTS,
        segments=segments,
    )
    await persist_analysis(meeting_id, outcome, provider="sample")
