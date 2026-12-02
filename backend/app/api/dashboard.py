"""Dashboard stat cards and recent meetings (HIS-05, FSD S-03)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.meetings import OPEN_STATUSES, list_meetings, today_ist, visible_to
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
    by_template: dict[str, int] = {}


@router.get("/dashboard", response_model=Dashboard)
async def dashboard(
    template: Annotated[str | None, Query(max_length=64)] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> Dashboard:
    tpl_rows = (
        await session.execute(
            select(Meeting.template, func.count())
            .where(visible_to(user), Meeting.status != "draft")
            .group_by(Meeting.template)
        )
    ).all()
    by_template: dict[str, int] = {}
    for slug, cnt in tpl_rows:
        key = str(slug or "general")
        by_template[key] = by_template.get(key, 0) + int(cnt)
    meetings = sum(by_template.values())
    # Tasks: those of my own meetings, plus workspace tasks linked to me (TEAM-04).
    mine = select(Meeting.id).where(Meeting.user_id == user.id, Meeting.status != "draft")
    my_tasks = or_(ActionItem.meeting_id.in_(mine), ActionItem.owner_user_id == user.id)
    open_tasks = (
        await session.execute(
            select(func.count()).where(my_tasks, ActionItem.status.in_(OPEN_STATUSES))
        )
    ).scalar_one()
    overdue = (  # BR-15: due < today (IST) and not completed
        await session.execute(
            select(func.count()).where(
                my_tasks,
                ActionItem.status != "completed",
                ActionItem.due_date < today_ist(),
            )
        )
    ).scalar_one()
    recent = (await list_meetings(template=template, user=user, session=session)).items[:5]
    return Dashboard(
        meetings=meetings,
        open_tasks=open_tasks,
        overdue=overdue,
        recent=recent,
        by_template=by_template,
    )
