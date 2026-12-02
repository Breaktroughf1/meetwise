"""Notes, decisions and action items on a meeting (REV-02..04, TSK-01). Ownership via RLS + 404."""

import uuid
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, delete, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.meetings import (
    action_item_out,
    analysis_out,
    decision_out,
    get_owned_meeting,
    get_visible_meeting,
    like_pattern,
    today_ist,
)
from app.core.db import get_user_session
from app.core.errors import AppError, not_found
from app.core.security import CurrentUser, get_current_user
from app.models import ActionItem, Analysis, Decision, Meeting, TranscriptSegment, WorkspaceMember
from app.schemas.meetings import (
    ActionItemCreate,
    ActionItemOut,
    ActionItemPatch,
    AnalysisOut,
    AnalysisPatch,
    DecisionCreate,
    DecisionOut,
    DecisionPatch,
    TaskList,
    TaskOut,
)
from app.services.analytics import track
from app.services.assignment import assignment_for, name_keys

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
    session: AsyncSession = Depends(get_user_session, scope="function"),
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
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> ActionItemOut:
    changes = body.model_dump(exclude_unset=True)
    meeting = await get_visible_meeting(session, user, meeting_id)
    if meeting.user_id != user.id:
        return await _assignee_update(session, user, meeting_id, item_id, changes)
    item = await _owned_item(session, user, meeting_id, item_id)
    if "owner_user_id" in changes:  # TEAM-04: link the owner to a member of the workspace
        member = changes.pop("owner_user_id")
        if member is not None and not (
            meeting.workspace_id
            and await session.scalar(
                select(WorkspaceMember.user_id).where(
                    WorkspaceMember.workspace_id == meeting.workspace_id,
                    WorkspaceMember.user_id == member,
                )
            )
        ):
            raise AppError("E-GEN-03", 422, fields=["owner_user_id"])
        item.owner_user_id = member
        item.edited_by_user = True
        item.needs_review = False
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
        for field in EDIT_FIELDS:
            if field in changes:
                await track("item_edited", user.id, field=field)  # ENG-03
    if "confirmed" in changes and changes["confirmed"] is not None:
        item.confirmed = changes["confirmed"]
        if item.confirmed:
            item.needs_review = False
            await track("item_confirmed", user.id, kind="action_item")
    await session.flush()
    await session.refresh(item)
    starts = {item.segment_idx: await _start_ms(session, meeting_id, item.segment_idx)}
    return action_item_out(item, starts)  # type: ignore[arg-type]


async def _assignee_update(
    session: AsyncSession,
    user: CurrentUser,
    meeting_id: uuid.UUID,
    item_id: uuid.UUID,
    changes: dict,
) -> ActionItemOut:
    """TEAM-04: the member a workspace task is linked to may change its status, nothing else."""
    item = (
        await session.execute(
            select(ActionItem).where(
                ActionItem.id == item_id,
                ActionItem.meeting_id == meeting_id,
                ActionItem.owner_user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if item is None or set(changes) - {"status"} or changes.get("status") is None:
        raise AppError("E-GEN-04", 409)
    item.status = changes["status"]
    await session.flush()
    await session.refresh(item)
    starts = {item.segment_idx: await _start_ms(session, meeting_id, item.segment_idx)}
    return action_item_out(item, starts)  # type: ignore[arg-type]


@router.delete("/action-items/{item_id}", status_code=204)
async def delete_action_item(
    meeting_id: uuid.UUID,
    item_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> None:
    item = await _owned_item(session, user, meeting_id, item_id)
    await session.execute(delete(ActionItem).where(ActionItem.id == item.id))
    await track("item_deleted", user.id, kind="action_item")


@router.patch("/decisions/{decision_id}", response_model=DecisionOut)
async def update_decision(
    meeting_id: uuid.UUID,
    decision_id: uuid.UUID,
    body: DecisionPatch,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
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
            await track("item_confirmed", user.id, kind="decision")
    await session.flush()
    await session.refresh(d)
    return decision_out(d, {d.segment_idx: await _start_ms(session, meeting_id, d.segment_idx)})  # type: ignore[dict-item]


@router.post("/decisions", status_code=201, response_model=DecisionOut)
async def create_decision(
    meeting_id: uuid.UUID,
    body: DecisionCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> DecisionOut:
    """REV-02: a decision the user adds. It has no AI evidence; it counts as reviewed."""
    await get_owned_meeting(session, user, meeting_id)
    d = Decision(
        meeting_id=meeting_id,
        decision_text=body.decision_text.strip(),
        source="user",
        confirmed=True,
        needs_review=False,
        edited_by_user=True,
    )
    session.add(d)
    await session.flush()
    await session.refresh(d)
    return decision_out(d, {})


@router.delete("/decisions/{decision_id}", status_code=204)
async def delete_decision(
    meeting_id: uuid.UUID,
    decision_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> None:
    await get_owned_meeting(session, user, meeting_id)
    result = await session.execute(
        delete(Decision).where(Decision.id == decision_id, Decision.meeting_id == meeting_id)
    )
    if not result.rowcount:  # type: ignore[attr-defined]
        raise not_found()


@router.patch("/analysis", response_model=AnalysisOut)
async def update_analysis(
    meeting_id: uuid.UUID,
    body: AnalysisPatch,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> AnalysisOut:
    """REV-02: edit the overview, key points or open questions of the current analysis. Edited
    sections are marked and survive a regenerate (AI-11)."""
    m = await get_owned_meeting(session, user, meeting_id)
    if m.status != "completed":
        # During a regenerate the worker carries edited sections over from the analysis it read
        # first; an edit made meanwhile would be lost silently, so it is refused (audit v3).
        raise AppError("E-GEN-04", 409)
    analysis = (
        await session.execute(
            select(Analysis)
            .where(Analysis.meeting_id == meeting_id, Analysis.is_current.is_(True))
            .order_by(Analysis.created_at.desc())
            .limit(1)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if analysis is None:
        raise AppError("E-GEN-04", 409)  # no notes yet (still processing or failed)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise AppError("E-GEN-03", 422, fields=["overview", "key_points", "open_questions"])
    edited = set(analysis.edited_sections or [])
    if "overview" in changes:
        analysis.overview = changes["overview"].strip()
    if "key_points" in changes:
        analysis.key_points = [
            {"topic": t["topic"].strip(), "points": [p.strip() for p in t["points"]]}
            for t in changes["key_points"]
        ]
    if "open_questions" in changes:
        analysis.open_questions = [q.strip() for q in changes["open_questions"]]
    analysis.edited_sections = sorted(edited | set(changes))
    await session.flush()
    await session.refresh(analysis)
    return analysis_out(analysis)


tasks_router = APIRouter(prefix="/action-items", tags=["tasks"])


@tasks_router.get("", response_model=TaskList)
async def list_tasks(
    status: Annotated[
        Literal["open", "pending", "in_progress", "completed", "all"], Query()
    ] = "open",
    owner: Annotated[str | None, Query(max_length=100)] = None,
    due: Annotated[Literal["all", "overdue", "week", "none"], Query()] = "all",
    assigned: Annotated[bool, Query()] = False,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> TaskList:
    """Tasks (TSK-02, S-08): tasks of my meetings plus workspace tasks linked to me (TEAM-04),
    due date ascending, undated last. `assigned` keeps the ones that are mine: linked to me, or
    (when not linked to anyone) owned by a name matching my display name."""
    today = today_ist()
    display_name = (
        await session.execute(
            text("select display_name from profiles where id = :id"), {"id": user.id}
        )
    ).scalar_one_or_none()
    keys = name_keys(display_name)
    query = (
        select(ActionItem, Meeting.title, Meeting.meeting_date, Meeting.participants)
        .join(Meeting, Meeting.id == ActionItem.meeting_id)
        .where(or_(Meeting.user_id == user.id, ActionItem.owner_user_id == user.id))
    )
    if assigned:
        normalized_owner = func.lower(
            func.regexp_replace(func.btrim(ActionItem.owner), r"\s+", " ", "g")
        )
        mine = [ActionItem.owner_user_id == user.id]
        if keys:
            mine.append(and_(ActionItem.owner_user_id.is_(None), normalized_owner.in_(keys)))
        query = query.where(or_(*mine))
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
    items = []
    for item, title, mdate, participants in rows.all():
        assignment = assignment_for(
            item.owner, item.owner_user_id, user.id, keys, participants or ()
        )
        if assigned and assignment is None:  # a first name shared with another participant
            continue
        items.append(
            TaskOut(
                **action_item_out(item, {}).model_dump(),
                meeting_id=item.meeting_id,
                meeting_title=title,
                meeting_date=mdate,
                assignment=assignment,
            )
        )
    return TaskList(items=items)
