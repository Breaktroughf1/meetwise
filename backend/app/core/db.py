"""Database access.

* `get_user_session` — per-request transaction that runs as the `meetwise_api` role (a member of
  `authenticated`, so the owner RLS policies apply) with the caller's JWT claims (docs/08 §3).
  Browser roles have no direct table access (migration 20261110000002, follow-up R-3).
* `service_session` — for background processing only (service role / owner connection); always
  scoped by an explicit meeting_id in the calling code.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import Depends
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user

API_ROLE = "meetwise_api"
# Background work runs as the least-privilege login role. Switching to it explicitly means a
# superuser login (local tooling, tests) still runs with exactly the production privileges.
SERVICE_ROLE = "meetwise_app"


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(
        settings.async_database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        # Works behind Supabase's transaction pooler (no server-side prepared statements).
        connect_args={
            "statement_cache_size": 0,
            "prepared_statement_cache_size": 0,
            "server_settings": {"application_name": settings.db_application_name},
        },
    )


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


@asynccontextmanager
async def user_session(user: CurrentUser) -> AsyncIterator[AsyncSession]:
    """Session whose every transaction runs as `meetwise_api` (RLS applies) with the user's claims.

    The role is applied in an `after_begin` hook, so it also holds for transactions started
    after an explicit `commit()` (e.g. before scheduling background work).
    """
    claim_set: dict[str, str] = {"sub": str(user.id), "role": "authenticated"}
    email = user.claims.get("email")
    if isinstance(email, str):
        # From the validated JWT (sign-in needs a confirmed address, DD-06): used only to match
        # workspace invitations to the invited address (TEAM-01).
        claim_set["email"] = email
    claims = json.dumps(claim_set)
    async with get_sessionmaker()() as session:

        @event.listens_for(session.sync_session, "after_begin")
        def _apply_rls(_sess, _trans, connection) -> None:  # type: ignore[no-untyped-def]
            connection.exec_driver_sql(f"set local role {API_ROLE}")
            connection.execute(
                text("select set_config('request.jwt.claims', :claims, true)"), {"claims": claims}
            )

        try:
            yield session
        except BaseException:
            await session.rollback()
            raise
        else:
            if session.in_transaction():
                await session.commit()


async def get_user_session(
    user: CurrentUser = Depends(get_current_user),
) -> AsyncIterator[AsyncSession]:
    """The request's database session; it commits when the endpoint returns.

    Use it as `Depends(get_user_session, scope="function")`: FastAPI's default scope ends a
    `yield` dependency after the response is sent, so a client could receive 200 and read the old
    row before the commit (tests/unit/test_session_commit_scope.py)."""
    async with user_session(user) as session:
        # A valid token for a deleted account (AUTH-05) must not keep working until it expires.
        # RR-5: once the user has a verified TOTP factor, only second-factor (aal2) tokens work.
        row = (
            await session.execute(
                text(
                    "select exists(select 1 from profiles where id = :id),"
                    " public.current_user_requires_aal2(), public.needs_onboarding()"
                ),
                {"id": user.id},
            )
        ).one()
        if not row[0]:
            if row[2]:  # AUTH-06: Google sign-up that has not passed the Welcome step yet
                raise AppError("E-AUTH-09", 403)
            raise AppError("E-AUTH-04", 401)
        if row[1] and user.claims.get("aal") != "aal2":
            raise AppError("E-AUTH-05", 403)
        yield session


@asynccontextmanager
async def service_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(text(f"set local role {SERVICE_ROLE}"))
        yield session


async def database_ok() -> bool:
    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("select 1"))
        return True
    except Exception:
        return False
