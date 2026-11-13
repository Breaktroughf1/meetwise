"""Dashboard stat cards and recent meetings (HIS-05, FSD S-03)."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.meetings import OPEN_STATUSES, list_meetings, today_ist
from app.core.db import get_user_session
from app.core.security import CurrentUser, get_current_user
from app.models import ActionItem, Meeting
from app.schemas.meetings import MeetingSummary

router = APIRouter(tags=["dashboard"])


class Dashboard(BaseModel):
    meetings: int
    open_tasks: int
    overdue: int
    recent: list[MeetingSummary]


@router.get("/dashboard", response_model=Dashboard)
async def dashboard(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> Dashboard:
    meetings = (
        await session.execute(
            select(func.count()).where(Meeting.user_id == user.id, Meeting.status != "draft")
        )
    ).scalar_one()
    mine = select(Meeting.id).where(Meeting.user_id == user.id, Meeting.status != "draft")
    open_tasks = (
        await session.execute(
            select(func.count()).where(
                ActionItem.meeting_id.in_(mine), ActionItem.status.in_(OPEN_STATUSES)
            )
        )
    ).scalar_one()
    overdue = (  # BR-15: due < today (IST) and not completed
        await session.execute(
            select(func.count()).where(
                ActionItem.meeting_id.in_(mine),
                ActionItem.status != "completed",
                ActionItem.due_date < today_ist(),
            )
        )
    ).scalar_one()
    recent = (await list_meetings(user=user, session=session)).items[:5]  # no filters
    return Dashboard(meetings=meetings, open_tasks=open_tasks, overdue=overdue, recent=recent)
