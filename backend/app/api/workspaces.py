"""Team workspaces (TEAM-01, TEAM-02; S-11). RLS enforces membership; these handlers add the
rules RLS cannot express (last admin, member limit, invite tokens). Unknown or foreign
workspaces return 404, like meetings."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from html import escape

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_user_session
from app.core.errors import AppError, not_found
from app.core.limits import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.models import Workspace, WorkspaceInvite, WorkspaceMember
from app.services.email import EmailError, send_email
from app.services.email import enabled as email_enabled

router = APIRouter(prefix="/workspaces", tags=["workspaces"])
invites_router = APIRouter(prefix="/workspace-invites", tags=["workspaces"])

MAX_MEMBERS = 20  # PRD TEAM-01 (members + open invites)
INVITE_TTL = timedelta(days=7)


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class WorkspaceSummary(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    members: int


class MemberOut(BaseModel):
    user_id: uuid.UUID
    role: str
    label: str  # display name, else the address they were invited at, else "Workspace creator"
    is_you: bool


class InviteOut(BaseModel):
    id: uuid.UUID
    email: str
    expires_at: datetime


class WorkspaceDetail(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    members: list[MemberOut]
    invites: list[InviteOut]  # admins only; empty for members


class InviteCreate(BaseModel):
    # A plain shape check (no extra dependency); the address only has to match the invitee's
    # verified sign-in email when the invite is accepted.
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InviteCreated(InviteOut):
    token: str  # shown once; the link is {app}/invite/{token}
    emailed: bool = False  # sent to the address when the API has an email sender (ENG-01 infra)


class AcceptInvite(BaseModel):
    token: str = Field(min_length=20, max_length=100)


class Accepted(BaseModel):
    workspace_id: uuid.UUID


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def member_role(session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID) -> str:
    """The caller's role, or 404 when they are not a member (RLS hides the rows anyway)."""
    role = await session.scalar(
        select(WorkspaceMember.role).where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id
        )
    )
    if role is None:
        raise not_found()
    return role


async def require_admin(session: AsyncSession, workspace_id: uuid.UUID, user: CurrentUser) -> None:
    if await member_role(session, workspace_id, user.id) != "admin":
        raise AppError("E-GEN-04", 409)


@router.post(
    "",
    status_code=201,
    response_model=WorkspaceSummary,
    dependencies=[Depends(rate_limit("workspace", 10, 3600))],
)
async def create_workspace(
    body: WorkspaceCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> WorkspaceSummary:
    name = " ".join(body.name.split())
    if not name:
        raise AppError("E-GEN-03", 422, fields=["name"])
    ws = await session.scalar(text("select public.create_workspace(:n)"), {"n": name})
    return WorkspaceSummary(id=ws, name=name, role="admin", members=1)


@router.get("", response_model=list[WorkspaceSummary])
async def list_workspaces(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> list[WorkspaceSummary]:
    counts = (
        select(WorkspaceMember.workspace_id, func.count().label("n"))
        .group_by(WorkspaceMember.workspace_id)
        .subquery()
    )
    rows = await session.execute(
        select(Workspace, WorkspaceMember.role, counts.c.n)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .join(counts, counts.c.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user.id)
        .order_by(Workspace.name)
    )
    return [WorkspaceSummary(id=w.id, name=w.name, role=r, members=n) for w, r, n in rows.all()]


@router.get("/{workspace_id}", response_model=WorkspaceDetail)
async def get_workspace(
    workspace_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> WorkspaceDetail:
    role = await member_role(session, workspace_id, user.id)
    ws = (await session.execute(select(Workspace).where(Workspace.id == workspace_id))).scalar_one()
    return WorkspaceDetail(
        id=ws.id,
        name=ws.name,
        role=role,
        members=await members_of(session, workspace_id, user.id),
        invites=await open_invites(session, workspace_id) if role == "admin" else [],
    )


async def members_of(
    session: AsyncSession, workspace_id: uuid.UUID, me: uuid.UUID
) -> list[MemberOut]:
    rows = await session.execute(
        text(
            """
            select m.user_id, m.role, p.display_name,
                   (select i.email from public.workspace_invites i
                     where i.workspace_id = m.workspace_id and i.accepted_at is not null
                       and exists (select 1 from public.workspace_members x
                                    where x.workspace_id = i.workspace_id and x.user_id = m.user_id)
                     order by i.accepted_at limit 1) as invited_as
              from public.workspace_members m
              left join public.profiles p on p.id = m.user_id
             where m.workspace_id = :ws
             order by m.role, m.joined_at
            """
        ),
        {"ws": workspace_id},
    )
    out = []
    for r in rows:
        label = (
            r.display_name or (r.invited_as if r.role == "member" else None) or "Workspace creator"
        )
        out.append(MemberOut(user_id=r.user_id, role=r.role, label=label, is_you=r.user_id == me))
    return out


async def open_invites(session: AsyncSession, workspace_id: uuid.UUID) -> list[InviteOut]:
    rows = (
        await session.execute(
            select(WorkspaceInvite)
            .where(
                WorkspaceInvite.workspace_id == workspace_id,
                WorkspaceInvite.accepted_at.is_(None),
                WorkspaceInvite.revoked_at.is_(None),
                WorkspaceInvite.expires_at > func.now(),
            )
            .order_by(WorkspaceInvite.created_at)
        )
    ).scalars()
    return [InviteOut(id=i.id, email=i.email, expires_at=i.expires_at) for i in rows]


@router.post(
    "/{workspace_id}/invites",
    status_code=201,
    response_model=InviteCreated,
    dependencies=[Depends(rate_limit("invite", 30, 3600))],
)
async def create_invite(
    workspace_id: uuid.UUID,
    body: InviteCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> InviteCreated:
    """TEAM-01: a 7-day link for one email address. The token is returned once (only its hash
    is stored); the admin shares the link. Members + open invites stay within 20."""
    await require_admin(session, workspace_id, user)
    members = await session.scalar(
        select(func.count()).where(WorkspaceMember.workspace_id == workspace_id)
    )
    pending = len(await open_invites(session, workspace_id))
    if (members or 0) + pending >= MAX_MEMBERS:
        raise AppError("E-GEN-04", 409)
    token = secrets.token_urlsafe(32)
    invite = WorkspaceInvite(
        workspace_id=workspace_id,
        email=body.email.strip().lower(),
        token_hash=token_hash(token),
        invited_by=user.id,
        expires_at=datetime.now(UTC) + INVITE_TTL,
    )
    session.add(invite)
    await session.flush()
    emailed = await _email_invite(session, workspace_id, invite.email, token)
    return InviteCreated(
        id=invite.id, email=invite.email, expires_at=invite.expires_at, token=token, emailed=emailed
    )


async def _email_invite(
    session: AsyncSession, workspace_id: uuid.UUID, email: str, token: str
) -> bool:
    """Sends the invitation to the invited address when the API has an email sender."""
    if not email_enabled():
        return False
    name = await session.scalar(select(Workspace.name).where(Workspace.id == workspace_id))
    origins = get_settings().cors_origins
    link = f"{origins[0] if origins else ''}/invite/{token}"
    subject = "You're invited to a MeetWise workspace"
    body = (
        f'You were invited to the MeetWise workspace "{name}".\n\nJoin: {link}\n\n'
        "The link works once, for this email address, and expires in 7 days. "
        "If you weren't expecting this, ignore this email."
    )
    html = (
        f"<p>You were invited to the MeetWise workspace <strong>{escape(name or '')}</strong>.</p>"
        f'<p><a href="{escape(link)}">Join the workspace</a></p>'
        "<p>The link works once, for this email address, and expires in 7 days. "
        "If you weren't expecting this, ignore this email.</p>"
    )
    try:
        return await send_email(email, subject, body, html, kind="invite")
    except EmailError:
        return False  # the admin can still copy the link


@router.delete("/{workspace_id}/invites/{invite_id}", status_code=204)
async def revoke_invite(
    workspace_id: uuid.UUID,
    invite_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> None:
    await require_admin(session, workspace_id, user)
    invite = (
        await session.execute(
            select(WorkspaceInvite).where(
                WorkspaceInvite.id == invite_id, WorkspaceInvite.workspace_id == workspace_id
            )
        )
    ).scalar_one_or_none()
    if invite is None:
        raise not_found()
    invite.revoked_at = datetime.now(UTC)


@router.delete("/{workspace_id}/members/{member_id}", status_code=204)
async def remove_member(
    workspace_id: uuid.UUID,
    member_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> None:
    """An admin removes a member, or a member leaves. The last admin cannot leave or be
    removed (the workspace would have nobody to manage it)."""
    role = await member_role(session, workspace_id, user.id)
    if member_id != user.id and role != "admin":
        raise AppError("E-GEN-04", 409)
    target = await session.scalar(
        select(WorkspaceMember.role).where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == member_id
        )
    )
    if target is None:
        raise not_found()
    if target == "admin":
        admins = await session.scalar(
            select(func.count()).where(
                WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.role == "admin"
            )
        )
        if (admins or 0) <= 1:
            raise AppError("E-GEN-04", 409)
    await session.execute(
        text("delete from public.workspace_members where workspace_id = :ws and user_id = :u"),
        {"ws": workspace_id, "u": member_id},
    )


@invites_router.post(
    "/accept",
    response_model=Accepted,
    dependencies=[Depends(rate_limit("invite_accept", 20, 3600))],
)
async def accept_invite(
    body: AcceptInvite,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> Accepted:
    """The signed-in user's email must be the invited address. Every reason an invite cannot be
    used (unknown, expired, revoked, used, other address, workspace full) gives the same 404."""
    ws = await session.scalar(
        text("select public.accept_workspace_invite(:h)"), {"h": token_hash(body.token)}
    )
    if ws is None:
        raise not_found()
    return Accepted(workspace_id=ws)
