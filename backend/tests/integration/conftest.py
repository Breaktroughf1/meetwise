"""Integration tests need the local Docker stack (docker/README.md). Skipped if the DB is down."""

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text

from app.core import db as db_module
from app.core.db import service_session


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


async def create_user(adult: bool = True) -> uuid.UUID:
    uid = uuid.uuid4()
    meta = '{"adult_confirmed": true, "privacy_notice_version": "v0.1"}' if adult else "{}"
    async with service_session() as s:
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
    async with service_session() as s:
        await s.execute(text("delete from auth.users where id = :id"), {"id": uid})


@pytest.fixture
async def two_users() -> AsyncIterator[tuple[uuid.UUID, uuid.UUID]]:
    a, b = await create_user(), await create_user()
    yield a, b
    await delete_user(a)
    await delete_user(b)
