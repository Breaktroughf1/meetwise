"""Job worker: claims queued jobs, runs the matching processing stage, keeps a lease alive.

Guarantees (with the `jobs` table, services/jobs.py):
* durable: jobs survive restarts; a crashed worker's job is re-queued when its lease expires;
* one active job per meeting; safe with several workers (FOR UPDATE SKIP LOCKED);
* BR-06: per-user limit in the claim query, global limit = this worker's concurrency;
* transient provider errors retry with backoff; permanent errors fail the meeting (FSD §5);
* stages are skipped when a previous attempt already finished them (idempotent re-runs).
Logs carry job/meeting IDs and error codes only.
"""

import asyncio
import contextlib
import logging
import pathlib
import time
import traceback
from collections.abc import Awaitable, Callable
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select, text

from app.core.config import Settings, get_settings
from app.core.db import service_session
from app.models import Meeting
from app.services import jobs as queue
from app.services.analytics import purge_old_events, track
from app.services.drafts import purge_stale_drafts
from app.services.processing import StageFailed, _set, analyze, transcribe
from app.services.providers import get_stt_provider
from app.services.reminders import send_daily_reminders
from app.services.retention import purge_expired_audio
from app.services.storage import get_storage

DRAFT_PURGE_EVERY_S = 10 * 60
RETENTION_EVERY_S = 60 * 60  # PRV-01: hourly check of a per-day setting

log = logging.getLogger("meetwise.worker")

# Provider outages and timeouts are worth retrying automatically; content problems are not.
TRANSIENT = {"E-STT-01", "E-STT-02", "E-AI-02"}
CRASH_CODE = {
    queue.TRANSCRIBE: ("transcribing", "E-STT-01"),
    queue.ANALYZE: ("analyzing", "E-AI-01"),
}
HEARTBEAT_FILE = Path("/tmp/meetwise-worker.alive")  # noqa: S108 (container tmpfs, health only)

Handler = Callable[[queue.ClaimedJob, Callable[[], Awaitable[None]]], Awaitable[None]]


def backoff(attempt: int) -> timedelta:
    return timedelta(seconds=min(30 * 4 ** (attempt - 1), 600))  # 30 s, 2 min, 8 min, cap 10


async def run_stage(job: queue.ClaimedJob, beat: Callable[[], Awaitable[None]]) -> None:
    """Run the processing stage for `job` (raises StageFailed on a known failure)."""
    async with service_session() as s:
        status = (
            await s.execute(select(Meeting.status).where(Meeting.id == job.meeting_id))
        ).scalar_one_or_none()
    if status is None:
        return  # meeting deleted meanwhile
    if job.type == queue.TRANSCRIBE:
        if status in ("analyzing", "completed"):
            return  # finished by an earlier attempt
        settings = get_settings()
        await transcribe(
            job.meeting_id, stt=get_stt_provider(settings), storage=get_storage(), heartbeat=beat
        )
    elif job.type == queue.ANALYZE:
        if status == "completed":
            return
        await analyze(job.meeting_id)


def crash_site(exc: BaseException) -> str:
    """Where it failed (file:line of the innermost frames), never the exception message, which
    may quote content (e.g. a pydantic error includes the input value)."""
    frames = traceback.extract_tb(exc.__traceback__)[-3:]
    return " <- ".join(f"{pathlib.Path(f.filename).name}:{f.lineno}" for f in reversed(frames))


class Worker:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        handler: Handler = run_stage,
        poll_seconds: float | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.handler = handler
        self.poll_seconds = poll_seconds or self.settings.worker_poll_seconds
        self.concurrency = self.settings.max_processing_total
        self.tasks: set[asyncio.Task[None]] = set()
        self.last_draft_purge = 0.0
        self.last_retention = 0.0

    async def execute(self, job: queue.ClaimedJob) -> None:
        extra = {"job_id": job.id, "meeting_id": str(job.meeting_id), "stage": job.type}
        lease = self.settings.job_lease_seconds

        async def beat() -> None:
            await queue.heartbeat(job.id)

        async def keep_alive() -> None:
            while True:
                await asyncio.sleep(max(lease / 3, 1))
                await beat()

        pulse = asyncio.create_task(keep_alive())
        try:
            await self.handler(job, beat)
        except asyncio.CancelledError:
            await asyncio.shield(queue.release(job.id))  # shutdown: hand the job back
            log.info("job released", extra=extra)
            raise
        except StageFailed as exc:
            await self._failed(
                job, exc.stage, exc.code, extra | {"error_detail": exc.detail or None}
            )
            return
        except Exception as exc:
            log.error(
                "job crashed",
                extra=extra | {"error_type": type(exc).__name__, "error_detail": crash_site(exc)},
            )
            stage, code = CRASH_CODE[job.type]
            await self._failed(job, stage, code, extra)
            return
        finally:
            pulse.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await pulse
        await self._succeeded(job, extra)

    async def _succeeded(self, job: queue.ClaimedJob, extra: dict[str, object]) -> None:
        async with service_session() as s:
            await queue.complete(s, job.id)
            if job.type == queue.TRANSCRIBE:
                status = (
                    await s.execute(select(Meeting.status).where(Meeting.id == job.meeting_id))
                ).scalar_one_or_none()
                if status == "analyzing":
                    await queue.enqueue(s, job.meeting_id, queue.ANALYZE)
        log.info("job done", extra=extra)

    async def _failed(
        self, job: queue.ClaimedJob, stage: str, code: str, extra: dict[str, object]
    ) -> None:
        if code in TRANSIENT and job.attempts < self.settings.job_max_attempts:
            await queue.retry_later(job.id, code, backoff(job.attempts))
            log.warning("job will retry", extra=extra | {"error_code": code})
            return
        async with service_session() as s:
            await queue.fail(s, job.id, code)
        await _set(job.meeting_id, status="failed", error_stage=stage, error_code=code)
        await track("processing_failed", None, stage=stage, error_code=code)  # ENG-03
        log.warning("job failed", extra=extra | {"error_code": code})

    async def tick(self) -> int:
        """Claim and start jobs up to the free capacity. Returns the number started."""
        started = 0
        while len(self.tasks) < self.concurrency:
            job = await queue.claim(self.settings.max_processing_per_user)
            if job is None:
                break
            task = asyncio.create_task(self.execute(job))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
            started += 1
        return started

    async def sweep(self) -> queue.SweepResult:
        result = await queue.sweep(self.settings.job_lease_seconds, self.settings.job_max_attempts)
        if result.requeued or result.timed_out or result.healed:
            log.warning(
                "sweep",
                extra={
                    "stage": "sweep",
                    "status_code": result.requeued,
                    "error_code": f"timed_out={len(result.timed_out)} healed={result.healed}",
                },
            )
        return result

    async def run(self, stop: asyncio.Event) -> None:
        log.info("worker started", extra={"stage": "worker"})
        last_sweep = 0.0
        try:
            while not stop.is_set():
                try:
                    if time.monotonic() - last_sweep > 15:
                        await self.sweep()
                        last_sweep = time.monotonic()
                    if time.monotonic() - self.last_draft_purge > DRAFT_PURGE_EVERY_S:
                        await purge_stale_drafts(get_storage())  # DD-02 abandoned uploads
                        self.last_draft_purge = time.monotonic()
                    if time.monotonic() - self.last_retention > RETENTION_EVERY_S:
                        await purge_expired_audio(get_storage())  # PRV-01 / BR-17
                        await purge_old_events()  # ENG-03: 180-day analytics retention
                        await send_daily_reminders()  # ENG-01: from 08:00 IST, once a day
                        self.last_retention = time.monotonic()
                    await self.tick()
                    with contextlib.suppress(OSError):
                        await asyncio.to_thread(HEARTBEAT_FILE.write_text, str(int(time.time())))
                except Exception as exc:  # DB hiccup: keep the worker alive
                    log.error("worker loop error", extra={"error_type": type(exc).__name__})
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), timeout=self.poll_seconds)
        finally:
            for task in list(self.tasks):
                task.cancel()
            await asyncio.gather(*self.tasks, return_exceptions=True)
            log.info("worker stopped", extra={"stage": "worker"})


async def drain(worker: Worker, *, limit_s: float = 30.0) -> None:
    """Test helper: process until no job is queued (runnable) or running."""
    deadline = time.monotonic() + limit_s
    while time.monotonic() < deadline:
        await worker.tick()
        if not worker.tasks:
            async with service_session() as s:
                active = (
                    await s.execute(
                        text(
                            "select count(*) from public.jobs where state = 'running'"
                            " or (state = 'queued' and run_after <= now())"
                        )
                    )
                ).scalar_one()
            if not active:
                return
        else:
            await asyncio.wait(worker.tasks, timeout=0.2)
    raise TimeoutError("jobs still pending")


__all__ = ["Worker", "backoff", "drain", "run_stage"]
