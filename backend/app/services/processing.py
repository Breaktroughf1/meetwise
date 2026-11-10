"""Background processing of a meeting (demo: FastAPI BackgroundTasks, DD-01).

State machine (FSD §3): uploaded → transcribing (audio only) → analyzing → completed | failed.
Runs with the service connection and is always scoped to one meeting_id. Logs carry IDs and
error codes only, never transcript text.
"""

import asyncio
import logging
import time
import uuid
import weakref
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from rapidfuzz import fuzz
from sqlalchemy import delete, insert, select, text, update

from app.core.config import get_settings
from app.core.db import service_session
from app.models import ActionItem, Analysis, Decision, Meeting, TranscriptSegment
from app.services import providers
from app.services.analysis_pipeline import AnalysisInvalid, AnalysisOutcome, run_analysis
from app.services.prompts import PromptSegment
from app.services.providers.base import LLMProvider, ProviderError, TranscriptionProvider
from app.services.providers.gemini import estimate_cost
from app.services.storage import Storage, StorageError, get_storage, owned_path

log = logging.getLogger("meetwise.processing")

STT_TIMEOUT_S = 20 * 60  # FSD §3
MIN_WORDS_SPEECH = 20  # BR-04
POLL_INTERVAL_S = 3.0
MIN_WORDS_ANALYSIS = 50  # E-AI-03
LLM_TIMEOUT_S = 5 * 60  # FSD §3


class StageFailed(Exception):
    def __init__(self, stage: str, code: str) -> None:
        super().__init__(code)
        self.stage = stage
        self.code = code


async def _set(meeting_id: uuid.UUID, **values: object) -> None:
    async with service_session() as s:
        await s.execute(update(Meeting).where(Meeting.id == meeting_id).values(**values))


async def transcribe(
    meeting_id: uuid.UUID,
    *,
    stt: TranscriptionProvider,
    storage: Storage,
    poll_interval: float = POLL_INTERVAL_S,
    timeout_s: float = STT_TIMEOUT_S,
) -> None:
    async with service_session() as s:
        meeting = (await s.execute(select(Meeting).where(Meeting.id == meeting_id))).scalar_one()
        try:
            file_path = owned_path(meeting.user_id, meeting.id, meeting.file_path)
        except StorageError:
            file_path = None
    if not file_path:
        raise StageFailed("transcribing", "E-STT-01")
    await _set(meeting_id, status="transcribing", error_code=None, error_stage=None)

    try:
        audio = await storage.download(file_path)
        job_id = await stt.submit(audio)
        await _set(meeting_id, stt_job_id=job_id)
        deadline = time.monotonic() + timeout_s
        while (result := await stt.poll(job_id)) is None:
            if time.monotonic() > deadline:
                raise StageFailed("transcribing", "E-STT-02")
            await asyncio.sleep(poll_interval)
    except ProviderError as exc:
        raise StageFailed("transcribing", exc.code) from exc

    settings = get_settings()
    if result.word_count < MIN_WORDS_SPEECH:
        raise StageFailed("transcribing", "E-STT-03")
    if result.duration_seconds and result.duration_seconds > settings.max_audio_min * 60:
        raise StageFailed("transcribing", "E-UPL-03")  # DD-05: duration from the provider

    async with service_session() as s:
        await s.execute(delete(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id))
        await s.execute(
            insert(TranscriptSegment),
            [
                {
                    "meeting_id": meeting_id,
                    "idx": i,
                    "start_ms": u.start_ms,
                    "end_ms": u.end_ms,
                    "speaker": u.speaker,
                    "text": u.text,
                    "original_text": u.text,
                }
                for i, u in enumerate(result.utterances)
            ],
        )
        await s.execute(
            update(Meeting)
            .where(Meeting.id == meeting_id)
            .values(status="analyzing", duration_seconds=result.duration_seconds)
        )


async def analyze(meeting_id: uuid.UUID, *, llm: LLMProvider | None = None) -> None:
    """Analysis step (D-08): one LLM call + code-side checks, persisted in one transaction."""
    llm = llm or providers.get_llm_provider(get_settings())
    async with service_session() as s:
        meeting = (await s.execute(select(Meeting).where(Meeting.id == meeting_id))).scalar_one()
        rows = (
            await s.execute(
                select(TranscriptSegment)
                .where(TranscriptSegment.meeting_id == meeting_id)
                .order_by(TranscriptSegment.idx)
            )
        ).scalars()
        segments = [PromptSegment(r.idx, r.start_ms, r.speaker, r.text) for r in rows]
        title, meeting_date, participants = (
            meeting.title,
            meeting.meeting_date,
            meeting.participants,
        )
    await _set(meeting_id, status="analyzing", error_code=None, error_stage=None)

    if sum(len(seg.text.split()) for seg in segments) < MIN_WORDS_ANALYSIS:
        raise StageFailed("analyzing", "E-AI-03")
    try:
        outcome = await asyncio.wait_for(
            run_analysis(
                llm,
                title=title,
                meeting_date=meeting_date,
                participants=list(participants),
                segments=segments,
            ),
            timeout=LLM_TIMEOUT_S,
        )
    except ProviderError as exc:
        raise StageFailed("analyzing", exc.code) from exc
    except AnalysisInvalid as exc:
        raise StageFailed("analyzing", "E-AI-01") from exc
    except TimeoutError as exc:
        raise StageFailed("analyzing", "E-AI-02") from exc

    log.info(
        "analysis done",
        extra={
            "meeting_id": str(meeting_id),
            "provider": llm.name,
            "input_tokens": outcome.input_tokens,
            "output_tokens": outcome.output_tokens,
        },
    )
    await persist_analysis(meeting_id, outcome, provider=llm.name)


async def persist_analysis(meeting_id: uuid.UUID, outcome: AnalysisOutcome, *, provider: str):
    """Replace AI items that are unconfirmed and unedited; keep the rest (BR-14)."""
    async with service_session() as s:
        await s.execute(
            update(Analysis).where(Analysis.meeting_id == meeting_id).values(is_current=False)
        )
        keep = {Decision: Decision.decision_text, ActionItem: ActionItem.task_text}
        kept_text: dict[type, list[str]] = {}
        for model, text_col in keep.items():
            await s.execute(
                delete(model).where(
                    model.meeting_id == meeting_id,
                    model.source == "ai",
                    model.confirmed.is_(False),
                    model.edited_by_user.is_(False),
                )
            )
            kept_text[model] = list(
                (await s.execute(select(text_col).where(model.meeting_id == meeting_id))).scalars()
            )

        def is_dupe(model: type, text_value: str) -> bool:
            return any(fuzz.token_sort_ratio(text_value, k) >= 90 for k in kept_text[model])

        s.add(
            Analysis(
                meeting_id=meeting_id,
                overview=outcome.overview,
                key_points=outcome.key_points,
                open_questions=outcome.open_questions,
                provider=provider,
                model=outcome.model,
                prompt_version=outcome.prompt_version,
                input_tokens=outcome.input_tokens,
                output_tokens=outcome.output_tokens,
                cost_usd=estimate_cost(outcome.model, outcome.input_tokens, outcome.output_tokens),
                is_current=True,
            )
        )
        for d in outcome.decisions:
            if not is_dupe(Decision, d.decision_text):
                s.add(
                    Decision(
                        meeting_id=meeting_id,
                        decision_text=d.decision_text,
                        evidence=d.evidence,
                        segment_idx=d.segment_idx,
                        needs_review=d.needs_review,
                        source="ai",
                    )
                )
        for a in outcome.action_items:
            if not is_dupe(ActionItem, a.task_text):
                s.add(
                    ActionItem(
                        meeting_id=meeting_id,
                        task_text=a.task_text[:300],
                        owner=a.owner,
                        due_date=a.due_date,
                        due_date_text=a.due_date_text,
                        evidence=a.evidence,
                        segment_idx=a.segment_idx,
                        confidence=a.confidence,
                        needs_review=a.needs_review,
                        status="pending",
                        source="ai",
                    )
                )
        await s.execute(
            update(Meeting)
            .where(Meeting.id == meeting_id)
            .values(
                status="completed",
                processed_at=datetime.now(UTC),
                error_code=None,
                error_stage=None,
            )
        )


# Semaphores belong to one event loop, so keep a set per loop (one loop in production).
_slots_by_loop: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, dict[str, asyncio.Semaphore]]"
_slots_by_loop = weakref.WeakKeyDictionary()


def _slots() -> dict[str, asyncio.Semaphore]:
    return _slots_by_loop.setdefault(asyncio.get_running_loop(), {})


def _slot(key: str, size: int) -> asyncio.Semaphore:
    slots = _slots()
    sem = slots.get(key)
    if sem is None:
        sem = slots[key] = asyncio.Semaphore(size)
    return sem


async def process_meeting(
    meeting_id: uuid.UUID,
    **kwargs: object,
) -> None:
    """BR-06: queue behind the per-user and global processing limits, then process."""
    settings = get_settings()
    async with service_session() as s:
        user_id = (
            await s.execute(select(Meeting.user_id).where(Meeting.id == meeting_id))
        ).scalar_one_or_none()
    if user_id is None:
        return
    user_slot = _slot(f"user:{user_id}", settings.max_processing_per_user)
    async with user_slot, _slot("global", settings.max_processing_total):
        await _process_meeting(meeting_id, **kwargs)  # type: ignore[arg-type]
    if not user_slot.locked() and getattr(user_slot, "_waiters", None) in (None, []):
        _slots().pop(f"user:{user_id}", None)  # forget idle users


async def _process_meeting(
    meeting_id: uuid.UUID,
    *,
    stt: TranscriptionProvider | None = None,
    storage: Storage | None = None,
    analyze_step: Callable[[uuid.UUID], Awaitable[None]] | None = None,
) -> None:
    settings = get_settings()
    stt = stt or providers.get_stt_provider(settings)
    storage = storage or get_storage()
    analyze_step = analyze_step or analyze
    extra = {"meeting_id": str(meeting_id)}
    try:
        async with service_session() as s:
            meeting = (
                await s.execute(select(Meeting).where(Meeting.id == meeting_id))
            ).scalar_one_or_none()
            if meeting is None:
                return
            # Retry sets status back to "uploaded" (redo transcription) or "analyzing".
            needs_stt = meeting.source_type == "audio" and meeting.status == "uploaded"
        log.info("processing started", extra=extra)
        if needs_stt:
            await transcribe(meeting_id, stt=stt, storage=storage)
        await analyze_step(meeting_id)
        log.info("processing finished", extra=extra)
    except StageFailed as exc:
        log.warning("processing failed", extra=extra | {"stage": exc.stage, "error_code": exc.code})
        await _set(meeting_id, status="failed", error_stage=exc.stage, error_code=exc.code)
    except Exception as exc:  # never leave a meeting stuck in a running state
        log.error("processing crashed", extra=extra | {"error_type": type(exc).__name__})
        async with service_session() as s:
            status = (
                await s.execute(select(Meeting.status).where(Meeting.id == meeting_id))
            ).scalar_one_or_none()
        stage = "transcribing" if status == "transcribing" else "analyzing"
        code = "E-STT-01" if stage == "transcribing" else "E-AI-01"
        await _set(meeting_id, status="failed", error_stage=stage, error_code=code)


STALE_AFTER = timedelta(minutes=30)  # longer than the STT (20 min) and LLM (5 min) timeouts
RUNNING = ("uploaded", "transcribing", "analyzing")


async def fail_stale_meetings(
    *, meeting_id: uuid.UUID | None = None, older_than: timedelta = STALE_AFTER
) -> int:
    """Mark meetings stuck in a running state (their in-process task was lost when the server
    restarted or slept, DD-01) as failed, so Retry becomes available. Returns rows changed."""
    cutoff = datetime.now(UTC) - older_than
    changed = 0
    async with service_session() as s:
        query = select(Meeting).where(Meeting.status.in_(RUNNING), Meeting.updated_at < cutoff)
        if meeting_id is not None:
            query = query.where(Meeting.id == meeting_id)
        for m in (await s.execute(query)).scalars():
            transcribing = m.status == "transcribing" or (
                m.status == "uploaded" and m.source_type == "audio"
            )
            m.status = "failed"
            m.error_stage = "transcribing" if transcribing else "analyzing"
            m.error_code = "E-STT-02" if transcribing else "E-AI-01"
            changed += 1
    if changed:
        log.warning("stale meetings failed", extra={"stage": "sweep", "status_code": changed})
    return changed


async def prune_rate_limits(older_than: timedelta = timedelta(days=1)) -> None:
    """Drop rate-limit rows of inactive keys (active keys are pruned on every check)."""
    async with service_session() as s:
        await s.execute(
            text("delete from public.rate_limit_hits where hit_at < :cutoff"),
            {"cutoff": datetime.now(UTC) - older_than},
        )
