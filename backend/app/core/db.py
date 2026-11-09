"""Database access.

* `get_user_session` — per-request transaction that runs as the `authenticated` role with the
  caller's JWT claims, so Postgres RLS applies to every query (docs/08 §3).
* `service_session` — for background processing only (service role / owner connection); always
  scoped by an explicit meeting_id in the calling code.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.security import CurrentUser, get_current_user


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(
        settings.async_database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        # Works behind Supabase's transaction pooler (no server-side prepared statements).
        connect_args={"statement_cache_size": 0, "prepared_statement_cache_size": 0},
    )


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


@asynccontextmanager
async def user_session(user: CurrentUser) -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(text("set local role authenticated"))
        await session.execute(
            text("select set_config('request.jwt.claims', :claims, true)"),
            {"claims": json.dumps({"sub": str(user.id), "role": "authenticated"})},
        )
        yield session


async def get_user_session(
    user: CurrentUser = Depends(get_current_user),
) -> AsyncIterator[AsyncSession]:
    async with user_session(user) as session:
        yield session


@asynccontextmanager
async def service_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session, session.begin():
        yield session


async def database_ok() -> bool:
    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("select 1"))
        return True
    except Exception:
        return False
