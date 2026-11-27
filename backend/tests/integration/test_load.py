"""NFR-02 load test (M7): 20 users each submit a meeting at the same time; the durable queue and
worker must process all 20 concurrently-submitted jobs exactly once, with the real analysis
pipeline (fake providers, so it measures our system, not the AI providers).

Opt-in (it takes a while): LOAD_TEST=1 uv run pytest -q -s tests/integration/test_load.py
Settings via env: LOAD_USERS (default 20), LOAD_CONCURRENCY (default 20).
"""

import asyncio
import os
import statistics
import time

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.worker.runner import Worker
from tests.integration.conftest import admin_session, create_user, delete_user
from tests.integration.test_meeting_endpoints import create

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(os.getenv("LOAD_TEST") != "1", reason="opt-in: LOAD_TEST=1"),
]
USERS = int(os.getenv("LOAD_USERS", "20"))
CONCURRENCY = int(os.getenv("LOAD_CONCURRENCY", "20"))
STATUS_SQL = "select id::text, status from meetings where id = any(cast(:ids as uuid[]))"


async def test_twenty_concurrent_jobs(api, auth_header) -> None:
    async with admin_session() as s:
        await s.execute(text("update jobs set state = 'done' where state in ('queued', 'running')"))
    users = [await create_user() for _ in range(USERS)]
    try:
        submitted = time.monotonic()
        gate = asyncio.Semaphore(5)  # uploads in parallel, within the API's connection pool

        async def submit(u):
            async with gate:
                return await create(api, auth_header(u))

        ids = await asyncio.gather(*(submit(u) for u in users))
        upload_s = time.monotonic() - submitted

        settings = get_settings().model_copy(
            update={
                "max_processing_total": CONCURRENCY,
                "max_processing_per_user": 2,
                "worker_poll_seconds": 0.05,
            }
        )
        worker = Worker(settings)
        stop = asyncio.Event()
        runner = asyncio.create_task(worker.run(stop))
        done_at: dict[str, float] = {}
        started = time.monotonic()
        while len(done_at) < len(ids) and time.monotonic() - started < 600:
            async with admin_session() as s:
                rows = (
                    await s.execute(
                        text(STATUS_SQL),
                        {"ids": ids},
                    )
                ).all()
            for mid, status in rows:
                if status in ("completed", "failed") and mid not in done_at:
                    done_at[mid] = time.monotonic() - started
            await asyncio.sleep(0.2)
        stop.set()
        await runner

        async with admin_session() as s:
            statuses = dict(
                (
                    await s.execute(
                        text(STATUS_SQL),
                        {"ids": ids},
                    )
                ).all()
            )
            runs = (
                await s.execute(
                    text(
                        "select meeting_id::text, count(*) from jobs"
                        " where meeting_id = any(cast(:ids as uuid[])) group by meeting_id"
                    ),
                    {"ids": ids},
                )
            ).all()
        times = sorted(done_at.values())
        p95 = times[int(0.95 * (len(times) - 1))] if times else float("inf")
        print(
            f"\nNFR-02 load: {len(ids)} meetings from {USERS} users, concurrency {CONCURRENCY}: "
            f"submitted in {upload_s:.1f}s; all done in {max(times):.1f}s; "
            f"median {statistics.median(times):.1f}s; p95 {p95:.1f}s"
        )
        assert set(statuses.values()) == {"completed"}, statuses
        assert all(n == 1 for _, n in runs)  # each meeting processed by exactly one job
    finally:
        for u in users:
            await delete_user(u)
