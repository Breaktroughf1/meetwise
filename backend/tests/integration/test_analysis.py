"""End-to-end processing of a pasted transcript with the fake LLM (D-08)."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import insert, select

from app.core.db import service_session
from app.models import ActionItem, Analysis, Decision, Meeting, TranscriptSegment
from app.services.processing import analyze, process_meeting
from app.services.providers.fake import DEMO_TRANSCRIPT, FakeLLMProvider
from app.services.transcript_text import parse_transcript_text

pytestmark = pytest.mark.asyncio


async def make_text_meeting(user_id: uuid.UUID, text: str) -> uuid.UUID:
    mid = uuid.uuid4()
    async with service_session() as s:
        await s.execute(
            insert(Meeting).values(
                id=mid,
                user_id=user_id,
                title="Capstone sprint planning",
                meeting_date=date(2026, 11, 14),
                participants=["Priya", "Ravi", "Anita"],
                source_type="pasted_text",
                status="uploaded",
                consent_confirmed_at=datetime.now(UTC),
            )
        )
        for seg in parse_transcript_text(text):
            s.add(
                TranscriptSegment(
                    meeting_id=mid,
                    idx=seg.idx,
                    start_ms=seg.start_ms,
                    speaker=seg.speaker,
                    text=seg.text,
                    original_text=seg.text,
                )
            )
    return mid


async def load(mid: uuid.UUID):
    async with service_session() as s:
        m = (await s.execute(select(Meeting).where(Meeting.id == mid))).scalar_one()
        items = (await s.execute(select(ActionItem).where(ActionItem.meeting_id == mid))).scalars()
        decisions = (await s.execute(select(Decision).where(Decision.meeting_id == mid))).scalars()
        analyses = (await s.execute(select(Analysis).where(Analysis.meeting_id == mid))).scalars()
        return m, list(items), list(decisions), list(analyses)


async def test_demo_transcript_completes_with_checked_notes(two_users) -> None:
    a, _ = two_users
    mid = await make_text_meeting(a, DEMO_TRANSCRIPT.read_text())

    async def step(meeting_id: uuid.UUID) -> None:
        await analyze(meeting_id, llm=FakeLLMProvider())

    await process_meeting(mid, analyze_step=step)
    m, items, decisions, analyses = await load(mid)
    assert m.status == "completed" and m.processed_at is not None
    assert len(analyses) == 1 and analyses[0].prompt_version == "analysis-v1.2"
    assert analyses[0].provider == "fake" and analyses[0].input_tokens
    assert len(decisions) == 4 and len(items) == 4
    assert all(i.status == "pending" for i in items)  # BR-13: injection cannot complete tasks
    spec = next(i for i in items if i.task_text.startswith("Write the API spec"))
    assert (spec.owner, spec.due_date, spec.needs_review) == ("Ravi", date(2026, 11, 20), False)
    slides = next(i for i in items if "slides" in i.task_text)
    assert slides.owner is None and slides.needs_review is True


async def test_short_transcript_fails_with_ai03(two_users) -> None:
    a, _ = two_users
    mid = await make_text_meeting(a, "Priya: Hi.\nRavi: Hello.")
    await process_meeting(mid, analyze_step=lambda m: analyze(m, llm=FakeLLMProvider()))
    m, *_ = await load(mid)
    assert (m.status, m.error_stage, m.error_code) == ("failed", "analyzing", "E-AI-03")


async def test_invalid_llm_output_fails_with_ai01(two_users) -> None:  # TC-21
    a, _ = two_users
    mid = await make_text_meeting(a, DEMO_TRANSCRIPT.read_text())
    bad = FakeLLMProvider(["{oops", "{still bad"])
    await process_meeting(mid, analyze_step=lambda m: analyze(m, llm=bad))
    m, items, *_ = await load(mid)
    assert (m.status, m.error_code) == ("failed", "E-AI-01")
    assert items == []


async def test_rerun_keeps_confirmed_items(two_users) -> None:  # BR-14
    a, _ = two_users
    mid = await make_text_meeting(a, DEMO_TRANSCRIPT.read_text())
    await analyze(mid, llm=FakeLLMProvider())
    async with service_session() as s:
        first = (await s.execute(select(ActionItem).where(ActionItem.meeting_id == mid))).scalars()
        keep = next(iter(first))
        keep.confirmed = True
        keep_id = keep.id
    await analyze(mid, llm=FakeLLMProvider())
    _, items, _, analyses = await load(mid)
    assert len(items) == 4  # confirmed one kept, its duplicate not re-added
    assert keep_id in {i.id for i in items}
    assert sum(1 for x in analyses if x.is_current) == 1


async def test_long_meeting_is_analysed_in_parts(two_users) -> None:  # AI-08, TC-23
    a, _ = two_users
    from tests.integration.test_long_meeting_failures import LONG_TEXT

    # Over the 25k-token threshold: the demo script repeated, plus a line at the very end.
    text = LONG_TEXT + "\n[54:50] Priya: Final call, we ship the beta on Friday."
    mid = await make_text_meeting(a, text)

    async def step(meeting_id: uuid.UUID) -> None:
        await analyze(meeting_id, llm=FakeLLMProvider())

    await process_meeting(mid, analyze_step=step)
    m, items, decisions, analyses = await load(mid)
    assert m.status == "completed"
    assert analyses[0].prompt_version == "analysis-v1.2+combine-v1.0"
    # The fake returns the same notes for every part: the merge de-duplicates them.
    assert len(decisions) == 4 and len(items) == 4
