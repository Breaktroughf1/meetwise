"""Background processing of a meeting via the durable worker queue.

State machine (FSD §3): uploaded → transcribing (audio only) → analyzing → completed | failed.
Runs with the service connection and is always scoped to one meeting_id. Logs carry IDs and
error codes only, never transcript text.
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from rapidfuzz import fuzz
from sqlalchemy import delete, insert, select, text, update

from app.core.config import get_settings
from app.core.db import service_session
from app.models import ActionItem, Analysis, Decision, Meeting, MeetingTemplate, TranscriptSegment
from app.services import providers
from app.services.analysis_pipeline import (
    AnalysisInvalid,
    AnalysisOutcome,
    planned_calls,
    run_analysis,
)
from app.services.analytics import track
from app.services.prompts import PromptSegment
from app.services.providers.base import LLMProvider, ProviderError, TranscriptionProvider
from app.services.providers.gemini import estimate_cost
from app.services.storage import Storage, StorageError, get_storage, owned_path
from app.services.stt_hints import build_word_hints

log = logging.getLogger("meetwise.processing")

STT_TIMEOUT_S = 20 * 60  # FSD §3
MIN_WORDS_SPEECH = 20  # BR-04
POLL_INTERVAL_S = 3.0
MIN_WORDS_ANALYSIS = 50  # E-AI-03
LLM_TIMEOUT_S = 5 * 60  # FSD §3, per planned LLM call (a long meeting makes several, AI-08)


class StageFailed(Exception):
    def __init__(self, stage: str, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.stage = stage
        self.code = code
        self.detail = detail  # content-free diagnostics for logs (provider status, schema paths)


async def _set(meeting_id: uuid.UUID, **values: object) -> None:
    async with service_session() as s:
        await s.execute(update(Meeting).where(Meeting.id == meeting_id).values(**values))


async def transcribe(
    meeting_id: uuid.UUID,
    *,
    stt: TranscriptionProvider,
    storage: Storage,
    heartbeat: Callable[[], Awaitable[None]] | None = None,
    poll_interval: float = POLL_INTERVAL_S,
    timeout_s: float = STT_TIMEOUT_S,
) -> None:
    async with service_session() as s:
        meeting = (await s.execute(select(Meeting).where(Meeting.id == meeting_id))).scalar_one()
        try:
            file_path = owned_path(meeting.user_id, meeting.id, meeting.file_path)
        except StorageError:
            file_path = None
        # A provider job from an interrupted attempt is resumed, not paid for twice (T-08).
        # In-process providers (local faster-whisper) lose their jobs on restart: submit again.
        resumable = getattr(stt, "resumable", True)
        resume_id = meeting.stt_job_id if meeting.status == "transcribing" and resumable else None
        word_hints = build_word_hints(
            meeting.participants or [], meeting.vocabulary or []
        )  # STT-05
    if not file_path:
        raise StageFailed("transcribing", "E-STT-01")

    try:
        if resume_id:
            job_id = resume_id
        else:
            await _set(meeting_id, status="transcribing", error_code=None, error_stage=None)
            audio = await storage.download(file_path)
            job_id = await stt.submit(audio, word_hints=word_hints or None)
            await _set(meeting_id, stt_job_id=job_id)
        deadline = time.monotonic() + timeout_s
        while (result := await stt.poll(job_id)) is None:
            if time.monotonic() > deadline:
                raise StageFailed("transcribing", "E-STT-02")
            if heartbeat:
                await heartbeat()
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
    """Analysis step: LLM call(s) + code-side checks, persisted in one transaction."""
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
        names = meeting.speaker_names or {}  # STT-04: renamed speakers reach the LLM
        segments = [
            PromptSegment(
                r.idx, r.start_ms, names.get(r.speaker, r.speaker) if r.speaker else None, r.text
            )
            for r in rows
        ]
        title, meeting_date, participants = (
            meeting.title,
            meeting.meeting_date,
            meeting.participants,
        )
        template_type = getattr(meeting, "template", "general") or "general"
        custom_tpl_name: str | None = None
        custom_tpl_instructions: str | None = None
        if template_type != "general":
            custom_tpl = await s.scalar(
                select(MeetingTemplate).where(
                    MeetingTemplate.user_id == meeting.user_id,
                    MeetingTemplate.slug == template_type,
                )
            )
            if custom_tpl:
                custom_tpl_name = custom_tpl.name
                custom_tpl_instructions = custom_tpl.instructions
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
                template_type=template_type,
                custom_template_name=custom_tpl_name,
                custom_template_instructions=custom_tpl_instructions,
            ),
            timeout=LLM_TIMEOUT_S * planned_calls(segments, llm),
        )
    except ProviderError as exc:
        raise StageFailed("analyzing", exc.code, str(exc)) from exc
    except AnalysisInvalid as exc:
        raise StageFailed("analyzing", "E-AI-01", f"invalid output: {exc}") from exc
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
    await _embed(meeting_id)
    await track(  # ENG-03
        "processing_completed", None, model=outcome.model, chunks=outcome.extra.get("chunks", 1)
    )


async def _embed(meeting_id: uuid.UUID) -> None:
    """SRCH-01: best effort; semantic search simply misses this meeting if it fails."""
    from app.services.semantic import embed_meeting

    try:
        count = await embed_meeting(meeting_id, providers.get_embedding_provider(get_settings()))
        log.info("embeddings stored", extra={"meeting_id": str(meeting_id), "status_code": count})
    except Exception as exc:
        log.warning(
            "embedding failed",
            extra={"meeting_id": str(meeting_id), "error_type": type(exc).__name__},
        )


async def persist_analysis(meeting_id: uuid.UUID, outcome: AnalysisOutcome, *, provider: str):
    """Replace AI items that are unconfirmed and unedited; keep the rest (BR-14). Sections the
    user edited in the previous analysis (REV-02) are carried over, not overwritten."""
    async with service_session() as s:
        previous = (
            await s.execute(
                select(Analysis)
                .where(Analysis.meeting_id == meeting_id, Analysis.is_current.is_(True))
                .order_by(Analysis.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        kept = set(previous.edited_sections or []) if previous else set()
        sections = {
            "overview": outcome.overview,
            "key_points": outcome.key_points,
            "open_questions": outcome.open_questions,
        }
        for name in kept & sections.keys():
            sections[name] = getattr(previous, name)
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
                overview=sections["overview"],
                key_points=sections["key_points"],
                open_questions=sections["open_questions"],
                edited_sections=sorted(kept),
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


async def process_meeting(
    meeting_id: uuid.UUID,
    *,
    stt: TranscriptionProvider | None = None,
    storage: Storage | None = None,
    analyze_step: Callable[[uuid.UUID], Awaitable[None]] | None = None,
) -> None:
    """Run all remaining stages of one meeting inline (tests, seed script). Production
    processing goes through the durable queue (app/worker)."""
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
            needs_stt = meeting.source_type in ("audio", "video") and meeting.status in (
                "uploaded",
                "transcribing",
            )
        log.info("processing started", extra=extra)
        if needs_stt:
            await transcribe(meeting_id, stt=stt, storage=storage)
        await analyze_step(meeting_id)
        log.info("processing finished", extra=extra)
    except StageFailed as exc:
        log.warning(
            "processing failed",
            extra=extra
            | {"stage": exc.stage, "error_code": exc.code, "error_detail": exc.detail or None},
        )
        await _set(meeting_id, status="failed", error_stage=exc.stage, error_code=exc.code)
        await track("processing_failed", None, stage=exc.stage, error_code=exc.code)
    except Exception as exc:  # never leave a meeting stuck in a running state
        log.error("processing crashed", extra=extra | {"error_type": type(exc).__name__})
        async with service_session() as s:
            status = (
                await s.execute(select(Meeting.status).where(Meeting.id == meeting_id))
            ).scalar_one_or_none()
        stage = "transcribing" if status == "transcribing" else "analyzing"
        code = "E-STT-01" if stage == "transcribing" else "E-AI-01"
        await _set(meeting_id, status="failed", error_stage=stage, error_code=code)


RUNNING = ("uploaded", "transcribing", "analyzing")


async def prune_rate_limits(older_than: timedelta = timedelta(days=1)) -> None:
    """Drop rate-limit rows of inactive keys (active keys are pruned on every check)."""
    async with service_session() as s:
        await s.execute(
            text("delete from public.rate_limit_hits where hit_at < :cutoff"),
            {"cutoff": datetime.now(UTC) - older_than},
        )
