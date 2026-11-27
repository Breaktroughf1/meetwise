"""Failure injection for long (chunked) meetings: repairs, outages, timeouts and crashes in the
middle of a multi-part analysis never leave partial notes behind (M3 #49)."""

import asyncio
import uuid

import pytest
from sqlalchemy import select

from app.core.db import service_session
from app.models import ActionItem, Analysis, Meeting
from app.services import processing
from app.services.chunking import CHUNK_THRESHOLD_TOKENS, estimate_tokens, plan_chunks
from app.services.processing import analyze, process_meeting
from app.services.prompts import PromptSegment
from app.services.providers.base import ProviderError
from app.services.providers.fake import DEMO_TRANSCRIPT, FakeLLMProvider
from app.services.transcript_text import parse_transcript_text
from tests.integration.conftest import finish_jobs
from tests.integration.test_analysis import make_text_meeting

pytestmark = pytest.mark.asyncio


def long_text() -> str:
    """The demo script repeated until it is over the chunking threshold (AI-08), whatever the
    sample's length."""
    demo, copies = DEMO_TRANSCRIPT.read_text(), 1
    while True:
        text = "\n".join([demo] * copies)
        segs = [
            PromptSegment(s.idx, s.start_ms, s.speaker, s.text) for s in parse_transcript_text(text)
        ]
        if estimate_tokens(segs) > CHUNK_THRESHOLD_TOKENS * 1.05:
            return text
        copies += 1


LONG_TEXT = long_text()


def n_parts() -> int:
    segs = [
        PromptSegment(s.idx, s.start_ms, s.speaker, s.text)
        for s in parse_transcript_text(LONG_TEXT)
    ]
    return len(plan_chunks(segs))


class ScriptedLLM(FakeLLMProvider):
    """Demo notes for every call, except the scripted call numbers (1-based)."""

    def __init__(self, script: dict[int, object]) -> None:
        super().__init__()
        self.script = script

    async def generate_json(self, system, user, schema):
        step = self.script.get(len(self.calls) + 1)
        if isinstance(step, BaseException):
            self.calls.append((system, user))
            raise step
        if isinstance(step, (int, float)):
            await asyncio.sleep(step)
        if isinstance(step, str):
            self.calls.append((system, user))
            from app.services.providers.base import LLMResult

            return LLMResult(text=step, model="fake-llm")
        return await super().generate_json(system, user, schema)


async def run(mid: uuid.UUID, llm) -> None:
    async def step(meeting_id: uuid.UUID) -> None:
        await analyze(meeting_id, llm=llm)

    await process_meeting(mid, analyze_step=step)


async def load(mid: uuid.UUID):
    async with service_session() as s:
        m = (await s.execute(select(Meeting).where(Meeting.id == mid))).scalar_one()
        analyses = (
            (await s.execute(select(Analysis).where(Analysis.meeting_id == mid))).scalars().all()
        )
        items = (
            (await s.execute(select(ActionItem).where(ActionItem.meeting_id == mid)))
            .scalars()
            .all()
        )
        return m, analyses, items


async def test_invalid_part_is_repaired_and_the_meeting_completes(two_users) -> None:
    a, _ = two_users
    mid = await make_text_meeting(a, LONG_TEXT)
    llm = ScriptedLLM({2: '{"not": "valid"}'})
    await run(mid, llm)
    m, analyses, _ = await load(mid)
    assert m.status == "completed"
    assert len(llm.calls) == n_parts() + 1 + 1  # parts + combine + one repair
    assert analyses[0].prompt_version == "analysis-v1.2+combine-v1.0"


async def test_outage_mid_regenerate_keeps_the_previous_notes(two_users) -> None:
    a, _ = two_users
    mid = await make_text_meeting(a, LONG_TEXT)
    await run(mid, FakeLLMProvider())
    _, before, items_before = await load(mid)
    async with service_session() as s:
        m = (await s.execute(select(Meeting).where(Meeting.id == mid))).scalar_one()
        m.status = "analyzing"  # as POST /regenerate does
    await run(mid, ScriptedLLM({2: ProviderError("E-AI-02", "busy", 503)}))
    m, after, items_after = await load(mid)
    assert m.status == "failed" and m.error_code == "E-AI-02"
    assert [x.id for x in after] == [x.id for x in before]  # no new analysis version
    assert sum(x.is_current for x in after) == 1
    assert {i.id for i in items_after} == {i.id for i in items_before}  # nothing replaced


async def test_timeout_scales_with_the_number_of_parts(two_users, monkeypatch) -> None:
    a, _ = two_users
    mid = await make_text_meeting(a, LONG_TEXT)
    # Each call takes 0.2 s: the whole run exceeds a 0.1 s-per-call budget, so it fails cleanly.
    monkeypatch.setattr(processing, "LLM_TIMEOUT_S", 0.1)
    await run(mid, ScriptedLLM({i: 0.2 for i in range(1, 20)}))
    m, analyses, items = await load(mid)
    assert m.status == "failed" and m.error_code == "E-AI-02"
    assert analyses == [] and items == []


async def test_crash_mid_chunk_then_retry_completes_without_duplicates(api, two_users, auth_header):
    a, _ = two_users
    mid = await make_text_meeting(a, LONG_TEXT)
    await run(mid, ScriptedLLM({2: RuntimeError("worker died")}))
    m, analyses, items = await load(mid)
    assert m.status == "failed" and m.error_code == "E-AI-01"  # crash path, never stuck
    assert analyses == [] and items == []

    await finish_jobs(mid)
    res = await api.post(f"/api/meetings/{mid}/retry", headers=auth_header(a))
    assert res.status_code == 202
    await run(mid, FakeLLMProvider())
    m, analyses, items = await load(mid)
    assert m.status == "completed" and len(analyses) == 1 and len(items) == 4
