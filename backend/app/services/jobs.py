"""Durable processing queue on the `jobs` table (T-08, ADR-006). SQL only; no business logic.

Lifecycle: queued -> running (claimed, lease = locked_at, renewed by heartbeat) -> done | failed,
or back to queued (transient error with backoff, released on shutdown, or lease expired).
A partial unique index allows one active (queued/running) job per meeting.
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import service_session

TRANSCRIBE = "transcribe"
ANALYZE = "analyze"
# A job whose worker kept dying until it ran out of attempts (FSD §3 timeouts).
TIMEOUT_FAILURE = {TRANSCRIBE: ("transcribing", "E-STT-02"), ANALYZE: ("analyzing", "E-AI-02")}


@dataclass(frozen=True)
class ClaimedJob:
    id: int
    meeting_id: uuid.UUID
    type: str
    attempts: int


async def enqueue(session: AsyncSession, meeting_id: uuid.UUID, job_type: str) -> bool:
    """Queue a job in the caller's transaction. Returns False if one is already active."""
    result = await session.execute(
        text(
            "insert into public.jobs (meeting_id, type) values (:m, :t)"
            " on conflict (meeting_id) where state in ('queued', 'running') do nothing"
        ),
        {"m": meeting_id, "t": job_type},
    )
    return bool(result.rowcount)


async def claim(per_user_limit: int) -> ClaimedJob | None:
    """Claim the oldest runnable job, skipping rows other workers hold and users already at
    their concurrent-processing limit (BR-06)."""
    async with service_session() as s:
        row = (
            await s.execute(
                text(
                    """
                    update public.jobs set state = 'running', locked_at = now(),
                                           attempts = attempts + 1
                    where id = (
                      select j.id from public.jobs j
                      join public.meetings m on m.id = j.meeting_id
                      where j.state = 'queued' and j.run_after <= now()
                        and (select count(*) from public.jobs r
                             join public.meetings rm on rm.id = r.meeting_id
                             where r.state = 'running' and rm.user_id = m.user_id) < :limit
                      order by j.run_after, j.id
                      for update of j skip locked
                      limit 1)
                    returning id, meeting_id, type, attempts
                    """
                ),
                {"limit": per_user_limit},
            )
        ).first()
    return ClaimedJob(row.id, row.meeting_id, row.type, row.attempts) if row else None


async def heartbeat(job_id: int) -> None:
    async with service_session() as s:
        await s.execute(
            text("update public.jobs set locked_at = now() where id = :id and state = 'running'"),
            {"id": job_id},
        )


async def complete(session: AsyncSession, job_id: int) -> None:
    await session.execute(
        text("update public.jobs set state = 'done', locked_at = null where id = :id"),
        {"id": job_id},
    )


async def retry_later(job_id: int, error_code: str, delay: timedelta) -> None:
    async with service_session() as s:
        await s.execute(
            text(
                "update public.jobs set state = 'queued', locked_at = null, last_error = :e,"
                " run_after = now() + :d where id = :id"
            ),
            {"id": job_id, "e": error_code, "d": delay},
        )


async def fail(session: AsyncSession, job_id: int, error_code: str) -> None:
    await session.execute(
        text(
            "update public.jobs set state = 'failed', locked_at = null, last_error = :e"
            " where id = :id"
        ),
        {"id": job_id, "e": error_code},
    )


async def release(job_id: int) -> None:
    """Hand an interrupted job back to the queue (graceful shutdown); the attempt is refunded."""
    async with service_session() as s:
        await s.execute(
            text(
                "update public.jobs set state = 'queued', locked_at = null,"
                " attempts = greatest(attempts - 1, 0) where id = :id and state = 'running'"
            ),
            {"id": job_id},
        )


@dataclass(frozen=True)
class SweepResult:
    requeued: int
    timed_out: list[tuple[uuid.UUID, str]]  # (meeting_id, job type) out of attempts
    healed: int


async def sweep(lease_seconds: int, max_attempts: int) -> SweepResult:
    """Recover from crashed workers: expired leases go back to the queue (or fail when out of
    attempts); meetings left in a running state without an active job get one (self-heal)."""
    async with service_session() as s:
        requeued = (
            await s.execute(
                text(
                    "update public.jobs set state = 'queued', locked_at = null, run_after = now(),"
                    " last_error = 'lease_expired'"
                    " where state = 'running' and attempts < :max"
                    " and locked_at < now() - make_interval(secs => :lease)"
                ),
                {"lease": lease_seconds, "max": max_attempts},
            )
        ).rowcount
        timed_out = [
            (r.meeting_id, r.type)
            for r in await s.execute(
                text(
                    "update public.jobs set state = 'failed', locked_at = null,"
                    " last_error = 'lease_expired'"
                    " where state = 'running' and attempts >= :max"
                    " and locked_at < now() - make_interval(secs => :lease)"
                    " returning meeting_id, type"
                ),
                {"lease": lease_seconds, "max": max_attempts},
            )
        ]
        for meeting_id, job_type in timed_out:  # before self-heal, so they are not re-queued
            stage, code = TIMEOUT_FAILURE[job_type]
            await s.execute(
                text(
                    "update public.meetings set status = 'failed', error_stage = :st,"
                    " error_code = :c where id = :m"
                ),
                {"m": meeting_id, "st": stage, "c": code},
            )
        healed = (
            await s.execute(
                text(
                    """
                    insert into public.jobs (meeting_id, type)
                    select m.id, case when m.status = 'uploaded'
                                       and m.source_type in ('audio', 'video')
                                      then 'transcribe' when m.status = 'transcribing'
                                      then 'transcribe' else 'analyze' end
                    from public.meetings m
                    where m.status in ('uploaded', 'transcribing', 'analyzing')
                      and m.updated_at < now() - interval '2 minutes'
                      and not exists (select 1 from public.jobs j where j.meeting_id = m.id
                                      and j.state in ('queued', 'running'))
                    on conflict (meeting_id) where state in ('queued', 'running') do nothing
                    """
                )
            )
        ).rowcount
    return SweepResult(requeued or 0, timed_out, healed or 0)
