"""ENG-05 pricing waitlist: signed-in users say which plan they would buy. Nothing is charged
and no payment details are collected. RLS limits every row to its user."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_user_session
from app.core.limits import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.services.analytics import track

router = APIRouter(prefix="/waitlist", tags=["pricing"])


class WaitlistIn(BaseModel):
    plan: Literal["student", "pro", "team"]
    billing: Literal["monthly", "yearly"] = "monthly"
    note: str | None = Field(default=None, max_length=500)


class WaitlistOut(WaitlistIn):
    created_at: datetime


@router.get("", response_model=WaitlistOut | None)
async def my_entry(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> WaitlistOut | None:
    row = (
        await session.execute(
            text("select plan, billing, note, created_at from public.waitlist where user_id = :u"),
            {"u": user.id},
        )
    ).one_or_none()
    return WaitlistOut(**row._mapping) if row else None


@router.put(
    "", response_model=WaitlistOut, dependencies=[Depends(rate_limit("waitlist", 20, 3600))]
)
async def join(
    body: WaitlistIn,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> WaitlistOut:
    note = " ".join(body.note.split()) if body.note else None
    row = (
        await session.execute(
            text(
                "insert into public.waitlist (user_id, plan, billing, note)"
                " values (:u, :p, :b, :n)"
                " on conflict (user_id) do update set plan = excluded.plan,"
                " billing = excluded.billing, note = excluded.note, updated_at = now()"
                " returning plan, billing, note, created_at"
            ),
            {"u": user.id, "p": body.plan, "b": body.billing, "n": note or None},
        )
    ).one()
    await track("waitlist_joined", user.id, plan=body.plan, billing=body.billing)  # no note
    return WaitlistOut(**row._mapping)


@router.delete("", status_code=204)
async def leave(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> None:
    await session.execute(text("delete from public.waitlist where user_id = :u"), {"u": user.id})
