"""Action items and decisions on a meeting (REV-02..04, TSK-01). Ownership via RLS + 404."""

import uuid
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.meetings import action_item_out, get_owned_meeting, like_pattern, today_ist
from app.core.db import get_user_session
from app.core.errors import AppError, not_found
from app.core.security import CurrentUser, get_current_user
from app.models import ActionItem, Decision, Meeting, TranscriptSegment
from app.schemas.meetings import (
    ActionItemCreate,
    ActionItemOut,
    ActionItemPatch,
    DecisionOut,
    DecisionPatch,
    TaskList,
    TaskOut,
)

router = APIRouter(prefix="/meetings/{meeting_id}", tags=["review"])
EDIT_FIELDS = ("task_text", "owner", "due_date", "status")


async def _start_ms(session: AsyncSession, meeting_id: uuid.UUID, idx: int | None) -> int | None:
    if idx is None:
        return None
    return (
        await session.execute(
            select(TranscriptSegment.start_ms).where(
                TranscriptSegment.meeting_id == meeting_id, TranscriptSegment.idx == idx
            )
        )
    ).scalar_one_or_none()


async def _owned_item(session, user, meeting_id: uuid.UUID, item_id: uuid.UUID) -> ActionItem:
    await get_owned_meeting(session, user, meeting_id)
    item = (
        await session.execute(
            select(ActionItem).where(ActionItem.id == item_id, ActionItem.meeting_id == meeting_id)
        )
    ).scalar_one_or_none()
    if item is None:
        raise not_found()
    return item


@router.post("/action-items", status_code=201, response_model=ActionItemOut)
async def create_action_item(
    meeting_id: uuid.UUID,
    body: ActionItemCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> ActionItemOut:
    await get_owned_meeting(session, user, meeting_id)
    item = ActionItem(
        meeting_id=meeting_id,
        task_text=body.task_text.strip(),
        owner=(body.owner or "").strip() or None,
        due_date=body.due_date,
        status=body.status,
        confidence="high",
        needs_review=False,
        confirmed=True,
        edited_by_user=True,
        source="user",
    )
    session.add(item)
    await session.flush()
    await session.refresh(item)
    return action_item_out(item, {})


@router.patch("/action-items/{item_id}", response_model=ActionItemOut)
async def update_action_item(
    meeting_id: uuid.UUID,
    item_id: uuid.UUID,
    body: ActionItemPatch,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> ActionItemOut:
    item = await _owned_item(session, user, meeting_id, item_id)
    changes = body.model_dump(exclude_unset=True)
    if "task_text" in changes and changes["task_text"] is None:
        raise AppError("E-GEN-03", 422, fields=["task_text"])
    edited = False
    for field in EDIT_FIELDS:
        if field in changes:
            value = changes[field]
            if field in ("task_text", "owner") and isinstance(value, str):
                value = value.strip() or None
            if field == "status" and value is None:
                continue
            setattr(item, field, value)
            edited = True
    if edited:  # FSD S-06: saving any field marks it user-edited and reviewed
        item.edited_by_user = True
        item.needs_review = False
    if "confirmed" in changes and changes["confirmed"] is not None:
        item.confirmed = changes["confirmed"]
        if item.confirmed:
            item.needs_review = False
    await session.flush()
    await session.refresh(item)
    starts = {item.segment_idx: await _start_ms(session, meeting_id, item.segment_idx)}
    return action_item_out(item, starts)  # type: ignore[arg-type]


@router.delete("/action-items/{item_id}", status_code=204)
async def delete_action_item(
    meeting_id: uuid.UUID,
    item_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> None:
    item = await _owned_item(session, user, meeting_id, item_id)
    await session.execute(delete(ActionItem).where(ActionItem.id == item.id))


@router.patch("/decisions/{decision_id}", response_model=DecisionOut)
async def update_decision(
    meeting_id: uuid.UUID,
    decision_id: uuid.UUID,
    body: DecisionPatch,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> DecisionOut:
    await get_owned_meeting(session, user, meeting_id)
    d = (
        await session.execute(
            select(Decision).where(Decision.id == decision_id, Decision.meeting_id == meeting_id)
        )
    ).scalar_one_or_none()
    if d is None:
        raise not_found()
    changes = body.model_dump(exclude_unset=True)
    if changes.get("decision_text"):
        d.decision_text = changes["decision_text"].strip()
        d.edited_by_user = True
        d.needs_review = False
    if changes.get("confirmed") is not None:
        d.confirmed = changes["confirmed"]
        if d.confirmed:
            d.needs_review = False
    await session.flush()
    await session.refresh(d)
    return DecisionOut(
        id=d.id,
        decision_text=d.decision_text,
        evidence=d.evidence,
        segment_idx=d.segment_idx,
        start_ms=await _start_ms(session, meeting_id, d.segment_idx),
        needs_review=d.needs_review,
        confirmed=d.confirmed,
        edited_by_user=d.edited_by_user,
        source=d.source,
    )


tasks_router = APIRouter(prefix="/action-items", tags=["tasks"])


@tasks_router.get("", response_model=TaskList)
async def list_tasks(
    status: Annotated[
        Literal["open", "pending", "in_progress", "completed", "all"], Query()
    ] = "open",
    owner: Annotated[str | None, Query(max_length=100)] = None,
    due: Annotated[Literal["all", "overdue", "week", "none"], Query()] = "all",
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> TaskList:
    """My Tasks (TSK-02, S-08): tasks across my meetings, due date ascending, undated last."""
    today = today_ist()
    query = (
        select(ActionItem, Meeting.title, Meeting.meeting_date)
        .join(Meeting, Meeting.id == ActionItem.meeting_id)
        .where(Meeting.user_id == user.id)
    )
    if status == "open":
        query = query.where(ActionItem.status.in_(("pending", "in_progress")))
    elif status != "all":
        query = query.where(ActionItem.status == status)
    if owner and owner.strip():
        query = query.where(ActionItem.owner.ilike(like_pattern(owner.strip()), escape="\\"))
    if due == "overdue":  # BR-15
        query = query.where(ActionItem.due_date < today, ActionItem.status != "completed")
    elif due == "week":
        query = query.where(ActionItem.due_date.between(today, today + timedelta(days=6)))
    elif due == "none":
        query = query.where(ActionItem.due_date.is_(None))
    rows = await session.execute(
        query.order_by(ActionItem.due_date.asc().nulls_last(), ActionItem.created_at).limit(500)
    )
    return TaskList(
        items=[
            TaskOut(
                **action_item_out(item, {}).model_dump(),
                meeting_id=item.meeting_id,
                meeting_title=title,
                meeting_date=mdate,
            )
            for item, title, mdate in rows.all()
        ]
    )
