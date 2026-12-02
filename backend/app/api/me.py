"""Account endpoints (AUTH-05, PRV-01, PRV-03, S-10): profile, audio retention, download my data
and account deletion."""

import json
import logging
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_user_session, service_session, user_session
from app.core.errors import AppError
from app.core.limits import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.models import DeletionLog, Meeting
from app.services.analytics import track
from app.services.data_export import build_export
from app.services.sample import analyze_sample, create_sample, existing_sample
from app.services.storage import Storage, StorageError, get_storage

router = APIRouter(prefix="/me", tags=["account"])
log = logging.getLogger("meetwise.api.me")


class Profile(BaseModel):
    id: str
    email: str | None
    display_name: str | None
    created_at: datetime
    meetings: int
    audio_retention_days: int = 30  # PRV-01: 7, 30 or -1 (keep)
    reminders_enabled: bool = True  # ENG-01 daily digest
    is_admin: bool = False  # M8 analytics dashboard (ADMIN_USER_IDS)


class ProfilePatch(BaseModel):
    """Only the fields sent are changed."""

    display_name: str | None = Field(default=None, max_length=80)
    audio_retention_days: Literal[7, 30, -1] | None = None
    reminders_enabled: bool | None = None


class Onboarding(BaseModel):
    """AUTH-06 Welcome step (same confirmations as the sign-up form, FSD S-01)."""

    adult_confirmed: Literal[True]
    privacy_notice_version: str = Field(min_length=1, max_length=20)


class DeleteAccount(BaseModel):
    confirm: str


async def _profile(session: AsyncSession, user: CurrentUser) -> Profile:
    row = (
        await session.execute(
            text(
                "select display_name, created_at, audio_retention_days, reminders_enabled"
                " from profiles where id = :id"
            ),
            {"id": user.id},
        )
    ).one()
    meetings = (
        await session.execute(select(func.count()).where(Meeting.user_id == user.id))
    ).scalar_one()
    email = user.claims.get("email")
    return Profile(
        id=str(user.id),
        email=email if isinstance(email, str) else None,
        display_name=row.display_name,
        created_at=row.created_at,
        meetings=meetings,
        audio_retention_days=row.audio_retention_days,
        reminders_enabled=row.reminders_enabled,
        is_admin=str(user.id).lower() in get_settings().admin_ids,
    )


@router.post(
    "/onboarding", status_code=204, dependencies=[Depends(rate_limit("onboarding", 10, 3600))]
)
async def complete_onboarding(
    body: Onboarding, user: CurrentUser = Depends(get_current_user)
) -> None:
    """Creates the profile of a Google sign-up once they confirm they are 18 or older and accept
    the privacy notice (AUTH-06). Idempotent; never changes an existing profile."""
    async with user_session(user) as session:
        ok = await session.scalar(
            text("select public.complete_onboarding(:v)"), {"v": body.privacy_notice_version}
        )
    if not ok:
        raise AppError("E-AUTH-04", 401)
    await track("signed_up", user.id, provider="google")  # ENG-03


@router.get("", response_model=Profile)
async def get_me(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> Profile:
    return await _profile(session, user)


@router.patch("", response_model=Profile, dependencies=[Depends(rate_limit("profile", 30, 3600))])
async def update_me(
    body: ProfilePatch,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> Profile:
    changes = body.model_dump(exclude_unset=True)
    if "display_name" in changes:
        name = " ".join((changes["display_name"] or "").split()) or None
        await session.execute(
            text("update profiles set display_name = :n where id = :id"), {"n": name, "id": user.id}
        )
    if changes.get("reminders_enabled") is not None:  # ENG-01
        await session.execute(
            text("update profiles set reminders_enabled = :r where id = :id"),
            {"r": changes["reminders_enabled"], "id": user.id},
        )
    if changes.get("audio_retention_days") is not None:  # PRV-01
        await session.execute(
            text("update profiles set audio_retention_days = :d where id = :id"),
            {"d": changes["audio_retention_days"], "id": user.id},
        )
    return await _profile(session, user)


class SampleMeeting(BaseModel):
    id: str


@router.post(
    "/sample-meeting",
    response_model=SampleMeeting,
    dependencies=[Depends(rate_limit("sample_meeting", 10, 3600))],
)
async def sample_meeting(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> SampleMeeting:
    """ENG-04: the user's sample meeting, created on first use (no AI provider is called)."""
    found = await existing_sample(session, user.id)
    if found is not None:
        return SampleMeeting(id=str(found))
    try:
        meeting_id = await create_sample(session, user.id)
        await session.commit()  # analysis runs in the service session and needs the rows
    except IntegrityError:  # created by a parallel request: return that one
        await session.rollback()
        found = await existing_sample(session, user.id)
        if found is None:
            raise AppError("E-GEN-01", 500) from None
        return SampleMeeting(id=str(found))
    await analyze_sample(meeting_id)
    log.info("sample meeting created", extra={"meeting_id": str(meeting_id)})
    return SampleMeeting(id=str(meeting_id))


@router.get("/export", dependencies=[Depends(rate_limit("data_export", 10, 3600))])
async def export_my_data(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> Response:
    """PRV-03: a JSON file with the profile and every meeting the user owns."""
    email = user.claims.get("email")
    data = await build_export(session, user.id, email if isinstance(email, str) else None)
    log.info("data export", extra={"user_id": str(user.id), "meetings": len(data["meetings"])})
    filename = f"meetwise-data-{datetime.now(UTC):%Y-%m-%d}.json"
    return Response(
        json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.delete("", status_code=204, dependencies=[Depends(rate_limit("delete_account", 5, 3600))])
async def delete_me(
    body: DeleteAccount,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
    storage: Storage = Depends(get_storage),
) -> None:
    """Delete the account and everything in it (AUTH-05): stored files, meetings, transcripts,
    notes and tasks (cascade from the profile), rate-limit rows and the login itself."""
    if body.confirm != "DELETE":
        raise AppError("E-GEN-03", 422, fields=["confirm"])
    await session.rollback()  # end the RLS transaction; the rest runs as the service

    bucket = get_settings().storage_bucket
    prefix = f"{user.id}/"
    async with service_session() as s:
        # Every object in the user's folder, including any left behind by failed uploads.
        paths = list(
            (
                await s.execute(
                    text(
                        "select name from storage.objects where bucket_id = :b"
                        " and starts_with(name, :p)"
                    ),
                    {"b": bucket, "p": prefix},
                )
            ).scalars()
        )
    try:
        for start in range(0, len(paths), 100):
            await storage.delete(paths[start : start + 100])
    except StorageError as exc:
        log.error("account delete: storage failed", extra={"user_id": str(user.id)})
        raise AppError("E-GEN-01", 500) from exc  # nothing else deleted yet; safe to retry

    async with service_session() as s:
        meeting_ids = list(
            (await s.execute(select(Meeting.id).where(Meeting.user_id == user.id))).scalars()
        )
        s.add_all(
            DeletionLog(user_id=user.id, meeting_id=mid, reason="account_delete")
            for mid in meeting_ids
        )
        s.add(DeletionLog(user_id=user.id, meeting_id=None, reason="account_delete"))
        await s.execute(
            text("delete from public.rate_limit_hits where key like :k"), {"k": f"%:{user.id}"}
        )
        # Cascades: auth sessions/identities, profile -> meetings -> all child rows.
        deleted = (
            await s.execute(text("select public.delete_account(:id)"), {"id": user.id})
        ).scalar_one()
        if not deleted:  # never report success for an account that still exists
            raise AppError("E-GEN-01", 500)
    log.info("account deleted", extra={"user_id": str(user.id)})
