"""Durable job worker (T-08 / R-2, ADR-006)."""

import asyncio
import uuid
from collections import Counter
from datetime import date, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.core.db import service_session, user_session
from app.core.security import CurrentUser
from app.models import Meeting
from app.services import jobs as queue
from app.services.processing import StageFailed
from app.services.providers.base import TranscriptionResult, Utterance
from app.worker import runner
from app.worker.runner import Worker, backoff, drain
from tests.integration.conftest import active_jobs, admin_session

pytestmark = pytest.mark.asyncio
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 200
DEMO = open("app/samples/sprint-planning.txt").read()


async def upload(api, headers, **extra) -> str:
    data = {
        "title": "t",
        "meeting_date": date.today().isoformat(),
        "source_type": "pasted_text",
        "consent": "true",
        "text": DEMO,
    }
    data.update(extra)
    files = None
    if data["source_type"] == "audio":
        data.pop("text")
        files = {"file": ("a.mp3", MP3, "audio/mpeg")}
    res = await api.post("/api/meetings", data=data, files=files, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def meeting(mid: str | uuid.UUID) -> Meeting:
    async with service_session() as s:
        return (
            await s.execute(select(Meeting).where(Meeting.id == uuid.UUID(str(mid))))
        ).scalar_one()


async def job_rows(mid: str | uuid.UUID) -> list[tuple]:
    async with admin_session() as s:
        return [
            tuple(r)
            for r in await s.execute(
                text(
                    "select type, state, attempts, last_error from jobs"
                    " where meeting_id = :m order by id"
                ),
                {"m": str(mid)},
            )
        ]


@pytest.fixture
def use_memory_storage(storage, monkeypatch):
    monkeypatch.setattr(runner, "get_storage", lambda: storage)
    return storage


@pytest.fixture
async def clean_queue():
    """Each worker test starts with an empty runnable queue (other tests leave queued jobs)."""
    async with admin_session() as s:
        await s.execute(text("update jobs set state = 'done' where state in ('queued', 'running')"))
    yield


def quick(settings_overrides: dict | None = None) -> Worker:
    from app.core.config import get_settings

    settings = get_settings().model_copy(update=settings_overrides or {})
    return Worker(settings, poll_seconds=0.05)


async def test_text_meeting_is_processed_from_the_queue(api, two_users, auth_header, clean_queue):
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    assert (await meeting(mid)).status == "uploaded"
    await drain(quick())
    assert (await meeting(mid)).status == "completed"
    assert await job_rows(mid) == [("analyze", "done", 1, None)]


async def test_audio_meeting_chains_transcribe_then_analyze(
    api, two_users, auth_header, use_memory_storage, clean_queue
) -> None:
    a, _ = two_users
    mid = await upload(api, auth_header(a), source_type="audio")
    await drain(quick())
    m = await meeting(mid)
    assert m.status == "completed" and m.duration_seconds
    assert await job_rows(mid) == [("transcribe", "done", 1, None), ("analyze", "done", 1, None)]


async def test_transient_error_retries_with_backoff(api, two_users, auth_header, clean_queue):
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    calls = Counter()

    async def flaky(job, beat):
        calls[job.id] += 1
        if calls[job.id] == 1:
            raise StageFailed("analyzing", "E-AI-02")
        await runner.run_stage(job, beat)

    w = quick()
    w.handler = flaky
    await w.tick()
    await asyncio.gather(*w.tasks)
    ((_type, state, attempts, err),) = await job_rows(mid)
    assert (state, attempts, err) == ("queued", 1, "E-AI-02")
    assert (await meeting(mid)).status != "failed"  # not the user's problem yet
    async with admin_session() as s:
        run_after = (
            await s.execute(
                text("select run_after - now() from jobs where meeting_id = :m"), {"m": mid}
            )
        ).scalar_one()
        assert run_after > timedelta(seconds=20)  # backoff
        await s.execute(text("update jobs set run_after = now() where meeting_id = :m"), {"m": mid})
    await drain(w)
    assert (await meeting(mid)).status == "completed"
    assert await job_rows(mid) == [("analyze", "done", 2, "E-AI-02")]


async def test_permanent_error_fails_the_meeting_once(api, two_users, auth_header, clean_queue):
    a, _ = two_users
    mid = await upload(api, auth_header(a), text="Priya: hi.\nRavi: hello.")  # < 50 words
    await drain(quick())
    m = await meeting(mid)
    assert (m.status, m.error_stage, m.error_code) == ("failed", "analyzing", "E-AI-03")
    assert await job_rows(mid) == [("analyze", "failed", 1, "E-AI-03")]


async def test_transient_error_out_of_attempts_fails(api, two_users, auth_header, clean_queue):
    a, _ = two_users
    mid = await upload(api, auth_header(a))

    async def down(job, beat):
        raise StageFailed("analyzing", "E-AI-02")

    w = quick({"job_max_attempts": 2})
    w.handler = down
    for _ in range(2):
        await w.tick()
        await asyncio.gather(*w.tasks)
        async with admin_session() as s:
            await s.execute(
                text("update jobs set run_after = now() where meeting_id = :m"), {"m": mid}
            )
    assert (await meeting(mid)).error_code == "E-AI-02"
    assert await job_rows(mid) == [("analyze", "failed", 2, "E-AI-02")]


async def test_crashed_worker_job_is_recovered(api, two_users, auth_header, clean_queue):
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    assert await queue.claim(2)  # a worker claimed it ... and died (no heartbeat)
    async with admin_session() as s:
        await s.execute(
            text("update jobs set locked_at = now() - interval '10 minutes' where meeting_id = :m"),
            {"m": mid},
        )
    w = quick()
    result = await w.sweep()
    assert result.requeued == 1
    await drain(w)
    assert (await meeting(mid)).status == "completed"
    assert await job_rows(mid) == [("analyze", "done", 2, "lease_expired")]


async def test_lease_expiry_out_of_attempts_fails_and_is_not_healed(
    api, two_users, auth_header, clean_queue
) -> None:
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    await queue.claim(2)
    async with admin_session() as s:
        await s.execute(
            text(
                "update jobs set attempts = 3, locked_at = now() - interval '1 hour'"
                " where meeting_id = :m"
            ),
            {"m": mid},
        )
    result = await quick().sweep()
    assert (uuid.UUID(mid), "analyze") in result.timed_out
    m = await meeting(mid)
    assert (m.status, m.error_code) == ("failed", "E-AI-02")
    assert await active_jobs(mid) == []  # Retry is now the user's choice


async def test_orphaned_meeting_is_self_healed(api, two_users, auth_header, clean_queue):
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    async with admin_session() as s:  # e.g. a meeting from before the queue existed
        await s.execute(text("delete from jobs where meeting_id = :m"), {"m": mid})
        await s.execute(text("alter table meetings disable trigger meetings_updated_at"))
        await s.execute(
            text("update meetings set updated_at = now() - interval '10 minutes' where id = :m"),
            {"m": mid},
        )
        await s.execute(text("alter table meetings enable trigger meetings_updated_at"))
    w = quick()
    assert (await w.sweep()).healed >= 1
    await drain(w)
    assert (await meeting(mid)).status == "completed"


async def test_per_user_and_global_limits(api, two_users, auth_header, clean_queue) -> None:
    a, b = two_users
    owner: dict[uuid.UUID, str] = {}
    for user, label, n in ((a, "a", 5), (b, "b", 3)):
        for _ in range(n):
            owner[uuid.UUID(await upload(api, auth_header(user)))] = label
    running = Counter()
    peak = Counter()

    async def slow(job, beat):
        who = owner[job.meeting_id]
        running[who] += 1
        running["total"] += 1
        peak[who] = max(peak[who], running[who])
        peak["total"] = max(peak["total"], running["total"])
        await asyncio.sleep(0.1)
        running[who] -= 1
        running["total"] -= 1

    w = quick({"max_processing_per_user": 2, "max_processing_total": 3})
    w.handler = slow
    await drain(w)
    assert peak["a"] == 2 and peak["b"] <= 2 and peak["total"] == 3
    for mid in owner:
        assert [s for _, s, *_ in await job_rows(mid)] == ["done"]


async def test_two_workers_never_run_the_same_job(api, two_users, auth_header, clean_queue):
    a, b = two_users
    mids = [await upload(api, auth_header(u)) for u in (a, a, b, b)]
    seen = Counter()

    async def record(job, beat):
        seen[job.id] += 1
        await asyncio.sleep(0.05)

    w1, w2 = quick(), quick()
    w1.handler = w2.handler = record
    for _ in range(4):
        await asyncio.gather(w1.tick(), w2.tick())
        await asyncio.gather(*w1.tasks, *w2.tasks)
    assert sum(seen.values()) == 4 and set(seen.values()) == {1}
    for mid in mids:
        assert [s for _, s, *_ in await job_rows(mid)] == ["done"]


async def test_shutdown_releases_in_flight_jobs(api, two_users, auth_header, clean_queue):
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    started = asyncio.Event()

    async def long(job, beat):
        started.set()
        await asyncio.sleep(60)

    w = quick()
    w.handler = long
    stop = asyncio.Event()
    run = asyncio.create_task(w.run(stop))
    await asyncio.wait_for(started.wait(), 5)
    stop.set()
    await asyncio.wait_for(run, 5)
    assert await job_rows(mid) == [("analyze", "queued", 0, None)]  # back in the queue, refunded


async def test_interrupted_transcription_resumes_provider_job(
    api, two_users, auth_header, use_memory_storage, clean_queue, monkeypatch
) -> None:
    a, _ = two_users
    mid = await upload(api, auth_header(a), source_type="audio")
    async with service_session() as s:  # an earlier attempt submitted the audio, then died
        m = (await s.execute(select(Meeting).where(Meeting.id == uuid.UUID(mid)))).scalar_one()
        m.status, m.stt_job_id = "transcribing", "provider-job-42"
    calls: list[str] = []

    class CountingSTT:
        name = "counting"

        async def submit(self, audio, *, word_hints=None):
            calls.append("submit")
            return "new-job"

        async def poll(self, job_id):
            calls.append(f"poll:{job_id}")
            return TranscriptionResult(
                [Utterance(0, 1000, "Speaker A", " ".join(["word"] * 60))], 60
            )

    monkeypatch.setattr(runner, "get_stt_provider", lambda settings: CountingSTT())
    await drain(quick())
    assert calls[0] == "poll:provider-job-42" and "submit" not in calls
    assert (await meeting(mid)).status == "completed"


async def test_interrupted_local_transcription_is_submitted_again(
    api, two_users, auth_header, use_memory_storage, clean_queue, monkeypatch
) -> None:
    """Local faster-whisper jobs live in the dead process: resubmit instead of E-STT-01."""
    a, _ = two_users
    mid = await upload(api, auth_header(a), source_type="audio")
    async with service_session() as s:
        m = (await s.execute(select(Meeting).where(Meeting.id == uuid.UUID(mid)))).scalar_one()
        m.status, m.stt_job_id = "transcribing", "job-from-dead-worker"
    calls: list[str] = []

    class LocalSTT:
        name = "local"
        resumable = False

        async def submit(self, audio, *, word_hints=None):
            calls.append("submit")
            return "new-job"

        async def poll(self, job_id):
            calls.append(f"poll:{job_id}")
            return TranscriptionResult(
                [Utterance(0, 1000, "Speaker A", " ".join(["word"] * 60))], 60
            )

    monkeypatch.setattr(runner, "get_stt_provider", lambda settings: LocalSTT())
    await drain(quick())
    assert calls[:2] == ["submit", "poll:new-job"]
    assert (await meeting(mid)).status == "completed"


async def test_already_finished_stage_is_skipped(
    api, two_users, auth_header, clean_queue, monkeypatch
) -> None:
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    async with service_session() as s:
        m = (await s.execute(select(Meeting).where(Meeting.id == uuid.UUID(mid)))).scalar_one()
        m.status = "completed"  # finished just before a crash, job not yet marked done

    async def must_not_run(*args, **kwargs):
        raise AssertionError("analysis re-ran")

    monkeypatch.setattr(runner, "analyze", must_not_run)
    await drain(quick())
    assert await job_rows(mid) == [("analyze", "done", 1, None)]


async def test_one_active_job_per_meeting(api, two_users, auth_header, clean_queue) -> None:
    a, _ = two_users
    mid = await upload(api, auth_header(a))
    async with service_session() as s:
        assert await queue.enqueue(s, uuid.UUID(mid), queue.ANALYZE) is False
    assert await active_jobs(mid) == [("analyze", "queued")]


async def test_users_can_only_enqueue_for_their_own_meetings(api, two_users, auth_header):
    a, b = two_users
    mid = await upload(api, auth_header(a))

    def as_user(uid):
        return CurrentUser(id=uid, claims={"sub": str(uid), "role": "authenticated"})

    with pytest.raises(DBAPIError):  # RLS: B cannot queue work on A's meeting
        async with user_session(as_user(b)) as s:
            await s.execute(
                text("insert into jobs (meeting_id, type) values (:m, 'analyze')"), {"m": mid}
            )
    with pytest.raises(DBAPIError, match="permission denied"):  # and nobody reads the queue
        async with user_session(as_user(a)) as s:
            await s.execute(text("select * from jobs"))


def test_backoff_schedule() -> None:
    assert [backoff(n).total_seconds() for n in (1, 2, 3, 4)] == [30, 120, 480, 600]
