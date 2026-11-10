"""Integration tests need the local Docker stack (docker/README.md). Skipped if the DB is down."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import db as db_module


def _db_available() -> bool:
    async def check() -> bool:
        ok = await db_module.database_ok()
        await db_module.get_engine().dispose()
        return ok

    return asyncio.run(check())


def pytest_collection_modifyitems(config, items):
    if not _db_available():
        skip = pytest.mark.skip(reason="database not reachable; start docker/docker-compose.yml")
        for item in items:
            if "integration" in str(item.fspath):
                item.add_marker(skip)


@pytest.fixture(autouse=True)
async def _fresh_engine() -> AsyncIterator[None]:
    # Engines are bound to an event loop; each test gets its own.
    db_module.get_engine.cache_clear()
    db_module.get_sessionmaker.cache_clear()
    yield
    await db_module.get_engine().dispose()
    db_module.get_engine.cache_clear()
    db_module.get_sessionmaker.cache_clear()


@asynccontextmanager
async def admin_session() -> AsyncIterator[AsyncSession]:
    """Test setup only: the raw login (superuser locally), e.g. to create auth users.
    Application code always runs as meetwise_app / meetwise_api."""
    async with db_module.get_sessionmaker()() as session, session.begin():
        yield session


async def create_user(adult: bool = True) -> uuid.UUID:
    uid = uuid.uuid4()
    meta = '{"adult_confirmed": true, "privacy_notice_version": "v0.1"}' if adult else "{}"
    async with admin_session() as s:
        await s.execute(
            text(
                "insert into auth.users (id, instance_id, aud, role, email, raw_user_meta_data,"
                " created_at, updated_at) values (:id, '00000000-0000-0000-0000-000000000000',"
                " 'authenticated', 'authenticated', :email, cast(:meta as jsonb), now(), now())"
            ),
            {"id": uid, "email": f"{uid}@example.test", "meta": meta},
        )
    return uid


async def delete_user(uid: uuid.UUID) -> None:
    async with admin_session() as s:
        await s.execute(text("delete from auth.users where id = :id"), {"id": uid})


@pytest.fixture
async def two_users() -> AsyncIterator[tuple[uuid.UUID, uuid.UUID]]:
    a, b = await create_user(), await create_user()
    yield a, b
    await delete_user(a)
    await delete_user(b)


@pytest.fixture
def storage():
    from app.services.storage import MemoryStorage

    return MemoryStorage()


@pytest.fixture
async def api(storage, monkeypatch):
    """httpx client on the app's event loop, with in-memory storage and recorded processing."""
    import httpx

    from app.main import create_app
    from app.services.storage import get_storage

    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def active_jobs(meeting_id: uuid.UUID | str) -> list[tuple[str, str]]:
    """(type, state) of the meeting's queued/running jobs."""
    async with admin_session() as s:
        rows = await s.execute(
            text(
                "select type, state from jobs where meeting_id = :m"
                " and state in ('queued', 'running') order by id"
            ),
            {"m": str(meeting_id)},
        )
        return [tuple(r) for r in rows]


async def finish_jobs(meeting_id: uuid.UUID | str) -> None:
    """Mark the meeting's jobs done (when a test processed it inline instead of via the worker)."""
    async with admin_session() as s:
        await s.execute(
            text("update jobs set state = 'done' where meeting_id = :m"), {"m": str(meeting_id)}
        )
