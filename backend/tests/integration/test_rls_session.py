import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import user_session
from app.core.security import CurrentUser

pytestmark = pytest.mark.asyncio


def as_user(uid: uuid.UUID) -> CurrentUser:
    return CurrentUser(id=uid, claims={"sub": str(uid), "role": "authenticated"})


INSERT = text(
    "insert into meetings (user_id, title, meeting_date, source_type, consent_confirmed_at)"
    " values (:uid, 'T', current_date, 'pasted_text', now()) returning id"
)


async def test_user_session_applies_rls(two_users) -> None:  # TC-03 via the API's DB layer
    a, b = two_users
    async with user_session(as_user(a)) as s:
        meeting_id = (await s.execute(INSERT, {"uid": a})).scalar_one()
        assert (await s.execute(text("select current_user"))).scalar_one() == "authenticated"

    async with user_session(as_user(b)) as s:
        rows = (await s.execute(text("select id from meetings"))).all()
        assert rows == []
        found = await s.execute(text("select 1 from meetings where id = :id"), {"id": meeting_id})
        assert found.first() is None

    async with user_session(as_user(a)) as s:
        rows = (await s.execute(text("select id from meetings"))).scalars().all()
        assert rows == [meeting_id]


async def test_user_cannot_insert_rows_for_someone_else(two_users) -> None:
    a, b = two_users
    with pytest.raises(DBAPIError):
        async with user_session(as_user(b)) as s:
            await s.execute(INSERT, {"uid": a})


async def test_rls_still_applies_after_explicit_commit(two_users) -> None:
    a, b = two_users
    async with user_session(as_user(a)) as s:
        await s.execute(INSERT, {"uid": a})
    async with user_session(as_user(b)) as s:
        await s.commit()  # ends the first transaction; the next one must be RLS-scoped too
        assert (await s.execute(text("select current_user"))).scalar_one() == "authenticated"
        assert (await s.execute(text("select count(*) from meetings"))).scalar_one() == 0
