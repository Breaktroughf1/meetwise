"""EXP-04 read-only share links (S-12) and ENG-02 feedback on notes."""

import hashlib
import secrets
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.meetings import get_owned_meeting, get_visible_meeting
from app.core import limits
from app.core.db import get_user_session, service_session
from app.core.errors import AppError, not_found
from app.core.limits import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.models import ActionItem, Analysis, Decision, Meeting
from app.services.analytics import track

router = APIRouter(tags=["sharing"])
SHARE_DAYS = (1, 7, 30)  # PRD EXP-04


class ShareCreate(BaseModel):
    days: Literal[1, 7, 30]


class ShareLinkOut(BaseModel):
    id: uuid.UUID
    expires_at: datetime
    created_at: datetime


class ShareCreated(ShareLinkOut):
    token: str  # shown once; the page is {app}/s/{token}


class SharedTask(BaseModel):
    task_text: str
    owner: str | None
    due_date: date | None
    due_date_text: str | None
    status: str
    confirmed: bool


class SharedDecision(BaseModel):
    decision_text: str
    confirmed: bool


class SharedNotes(BaseModel):
    """Notes only: no transcript, evidence quotes, audio or participant list."""

    title: str
    meeting_date: date
    duration_seconds: int | None
    overview: str
    key_points: list[dict]
    decisions: list[SharedDecision]
    action_items: list[SharedTask]
    open_questions: list[str]
    expires_at: datetime


class FeedbackIn(BaseModel):
    rating: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackOut(BaseModel):
    rating: Literal["up", "down"]
    comment: str | None


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post(
    "/meetings/{meeting_id}/share-links",
    status_code=201,
    response_model=ShareCreated,
    dependencies=[Depends(rate_limit("share", 30, 3600))],
)
async def create_share_link(
    meeting_id: uuid.UUID,
    body: ShareCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> ShareCreated:
    m = await get_owned_meeting(session, user, meeting_id)
    if m.status != "completed":
        raise AppError("E-GEN-04", 409)
    token = secrets.token_urlsafe(32)
    row = (
        await session.execute(
            text(
                "insert into public.share_links (meeting_id, token_hash, created_by, expires_at)"
                " values (:m, :h, :u, :e) returning id, expires_at, created_at"
            ),
            {
                "m": meeting_id,
                "h": token_hash(token),
                "u": user.id,
                "e": datetime.now(UTC) + timedelta(days=body.days),
            },
        )
    ).one()
    await track("share_link_created", user.id, days=body.days)
    return ShareCreated(
        id=row.id, expires_at=row.expires_at, created_at=row.created_at, token=token
    )


@router.get("/meetings/{meeting_id}/share-links", response_model=list[ShareLinkOut])
async def list_share_links(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> list[ShareLinkOut]:
    await get_owned_meeting(session, user, meeting_id)
    rows = await session.execute(
        text(
            "select id, expires_at, created_at from public.share_links where meeting_id = :m"
            " and revoked_at is null and expires_at > now() order by created_at desc"
        ),
        {"m": meeting_id},
    )
    return [ShareLinkOut(id=r.id, expires_at=r.expires_at, created_at=r.created_at) for r in rows]


@router.delete("/meetings/{meeting_id}/share-links/{link_id}", status_code=204)
async def revoke_share_link(
    meeting_id: uuid.UUID,
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> None:
    await get_owned_meeting(session, user, meeting_id)
    result = await session.execute(
        text(
            "update public.share_links set revoked_at = now()"
            " where id = :i and meeting_id = :m and revoked_at is null"
        ),
        {"i": link_id, "m": meeting_id},
    )
    if not result.rowcount:  # type: ignore[attr-defined]
        raise not_found()


SHARED_PER_MINUTE = 60


@router.get("/shared/{token}", response_model=SharedNotes)
async def shared_notes(token: str, request: Request, response: Response) -> SharedNotes:
    """Public, no account needed (EXP-04). Looked up by token hash with the service role; every
    unusable link (unknown, expired, revoked, meeting not completed) gives the same 404."""
    client = request.client.host if request.client else "unknown"
    await limits.limiter.acheck(f"shared:{client}", SHARED_PER_MINUTE, 60)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    if not (20 <= len(token) <= 100):
        raise not_found()
    async with service_session() as s:
        link = (
            await s.execute(
                text(
                    "select meeting_id, expires_at from public.share_links where token_hash = :h"
                    " and revoked_at is null and expires_at > now()"
                ),
                {"h": token_hash(token)},
            )
        ).one_or_none()
        if link is None:
            raise not_found()
        m = (await s.execute(select(Meeting).where(Meeting.id == link.meeting_id))).scalar_one()
        analysis = (
            await s.execute(
                select(Analysis)
                .where(Analysis.meeting_id == m.id, Analysis.is_current.is_(True))
                .order_by(Analysis.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if m.status != "completed" or analysis is None:
            raise not_found()
        decisions = (
            await s.execute(
                select(Decision).where(Decision.meeting_id == m.id).order_by(Decision.created_at)
            )
        ).scalars()
        items = (
            await s.execute(
                select(ActionItem)
                .where(ActionItem.meeting_id == m.id)
                .order_by(ActionItem.due_date.asc().nulls_last(), ActionItem.created_at)
            )
        ).scalars()
        return SharedNotes(
            title=m.title,
            meeting_date=m.meeting_date,
            duration_seconds=m.duration_seconds,
            overview=analysis.overview,
            key_points=analysis.key_points,
            decisions=[
                SharedDecision(decision_text=d.decision_text, confirmed=d.confirmed)
                for d in decisions
            ],
            action_items=[
                SharedTask(
                    task_text=i.task_text,
                    owner=i.owner,
                    due_date=i.due_date,
                    due_date_text=i.due_date_text,
                    status=i.status,
                    confirmed=i.confirmed,
                )
                for i in items
            ],
            open_questions=analysis.open_questions,
            expires_at=link.expires_at,
        )


@router.put(
    "/meetings/{meeting_id}/feedback",
    response_model=FeedbackOut,
    dependencies=[Depends(rate_limit("feedback", 60, 3600))],
)
async def give_feedback(
    meeting_id: uuid.UUID,
    body: FeedbackIn,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> FeedbackOut:
    """ENG-02: thumbs up/down plus an optional comment, one per user per meeting (stored with
    the meeting id). Anyone who can see the meeting may rate it."""
    await get_visible_meeting(session, user, meeting_id)
    comment = " ".join((body.comment or "").split()) or None
    await session.execute(
        text(
            "insert into public.feedback (meeting_id, user_id, rating, comment)"
            " values (:m, :u, :r, :c)"
            " on conflict (meeting_id, user_id) do update set rating = excluded.rating,"
            " comment = excluded.comment, updated_at = now()"
        ),
        {"m": meeting_id, "u": user.id, "r": 1 if body.rating == "up" else -1, "c": comment},
    )
    await track("feedback", user.id, rating=body.rating)
    return FeedbackOut(rating=body.rating, comment=comment)


@router.get("/meetings/{meeting_id}/feedback", response_model=FeedbackOut | None)
async def my_feedback(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> FeedbackOut | None:
    await get_visible_meeting(session, user, meeting_id)
    row = (
        await session.execute(
            text(
                "select rating, comment from public.feedback where meeting_id = :m and user_id = :u"
            ),
            {"m": meeting_id, "u": user.id},
        )
    ).one_or_none()
    if row is None:
        return None
    return FeedbackOut(rating="up" if row.rating > 0 else "down", comment=row.comment)
