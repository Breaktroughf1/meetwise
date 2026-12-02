"""Meeting templates CRUD API (built-in personas + user-defined custom templates)."""

import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.meetings import visible_to
from app.core.db import get_user_session
from app.core.errors import AppError
from app.core.security import CurrentUser, get_current_user
from app.models import Meeting, MeetingTemplate
from app.services.prompts import TEMPLATE_INSTRUCTIONS

router = APIRouter(prefix="/templates", tags=["templates"])

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
MAX_CUSTOM_TEMPLATES = 50


class TemplateOut(BaseModel):
    id: str
    slug: str
    name: str
    description: str
    instructions: str
    is_builtin: bool
    meeting_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TemplateList(BaseModel):
    items: list[TemplateOut]


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=240)
    instructions: str = Field(min_length=10, max_length=4000)
    slug: str | None = Field(default=None, max_length=64)


class TemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=240)
    instructions: str | None = Field(default=None, min_length=10, max_length=4000)


BUILTIN_TEMPLATES: list[dict[str, str]] = [
    {
        "slug": "general",
        "name": "General meeting",
        "description": "Balanced summary, decisions, action items and open questions.",
        "instructions": (
            "Provide a balanced executive overview, clear key points grouped by topic, "
            "explicit decisions, concrete action items with owners and deadlines, "
            "and open questions."
        ),
    },
    {
        "slug": "sprint_planning",
        "name": "Sprint planning or review",
        "description": "Sprint goals, committed stories, technical dependencies and blockers.",
        "instructions": TEMPLATE_INSTRUCTIONS["sprint_planning"].strip(),
    },
    {
        "slug": "sales_bant",
        "name": "Sales discovery or demo",
        "description": "Budget, authority, need, timeline (BANT), objections and follow-ups.",
        "instructions": TEMPLATE_INSTRUCTIONS["sales_bant"].strip(),
    },
    {
        "slug": "one_on_one",
        "name": "One-to-one",
        "description": "Feedback, morale, career growth goals and mutual commitments.",
        "instructions": TEMPLATE_INSTRUCTIONS["one_on_one"].strip(),
    },
    {
        "slug": "executive_brief",
        "name": "Executive or board briefing",
        "description": "Strategy, governance, ROI, headcount and business risks.",
        "instructions": TEMPLATE_INSTRUCTIONS["executive_brief"].strip(),
    },
]

BUILTIN_SLUGS: set[str] = {t["slug"] for t in BUILTIN_TEMPLATES}


def slugify_template_name(name: str) -> str:
    """Turn a template display name into a valid lowercase slug (2..64 chars)."""
    base = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    if len(base) < 2:
        base = f"tpl_{uuid.uuid4().hex[:8]}"
    return base[:56]


def _to_out(row: MeetingTemplate, count: int = 0) -> TemplateOut:
    return TemplateOut(
        id=str(row.id),
        slug=row.slug,
        name=row.name,
        description=row.description,
        instructions=row.instructions,
        is_builtin=False,
        meeting_count=count,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _counts_by_template(session: AsyncSession, user: CurrentUser) -> dict[str, int]:
    rows = (
        await session.execute(
            select(Meeting.template, func.count())
            .where(visible_to(user), Meeting.status != "draft")
            .group_by(Meeting.template)
        )
    ).all()
    counts: dict[str, int] = {}
    for slug, cnt in rows:
        key = str(slug or "general")
        counts[key] = counts.get(key, 0) + int(cnt)
    return counts


@router.get("", response_model=TemplateList)
async def list_templates(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> TemplateList:
    """List built-in templates and the signed-in user's custom templates with meeting counts."""
    counts = await _counts_by_template(session, user)
    custom_rows = (
        (
            await session.execute(
                select(MeetingTemplate)
                .where(MeetingTemplate.user_id == user.id)
                .order_by(MeetingTemplate.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    items: list[TemplateOut] = [
        TemplateOut(
            id=f"builtin:{t['slug']}",
            slug=t["slug"],
            name=t["name"],
            description=t["description"],
            instructions=t["instructions"],
            is_builtin=True,
            meeting_count=counts.get(t["slug"], 0),
        )
        for t in BUILTIN_TEMPLATES
    ]
    items.extend(_to_out(row, counts.get(row.slug, 0)) for row in custom_rows)
    return TemplateList(items=items)


@router.post("", response_model=TemplateOut, status_code=status.HTTP_201_CREATED)
async def create_template(
    body: TemplateCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> TemplateOut:
    name = " ".join(body.name.split())
    description = " ".join(body.description.split())
    instructions = body.instructions.strip()
    if not name or len(instructions) < 10:
        raise AppError("E-GEN-03", 422, fields=["name", "instructions"])

    existing_count = (
        await session.execute(select(func.count()).where(MeetingTemplate.user_id == user.id))
    ).scalar_one()
    if existing_count >= MAX_CUSTOM_TEMPLATES:
        raise AppError("E-GEN-04", 400)

    if body.slug is not None and body.slug.strip():
        slug = body.slug.strip().lower()
        if not SLUG_RE.match(slug) or slug in BUILTIN_SLUGS:
            raise AppError("E-GEN-03", 422, fields=["slug"])
    else:
        base_slug = slugify_template_name(name)
        existing_slugs = set(
            (
                await session.execute(
                    select(MeetingTemplate.slug).where(MeetingTemplate.user_id == user.id)
                )
            )
            .scalars()
            .all()
        )
        slug = base_slug
        if slug in BUILTIN_SLUGS or slug in existing_slugs:
            suffix = 2
            while (
                f"{base_slug}_{suffix}" in BUILTIN_SLUGS
                or f"{base_slug}_{suffix}" in existing_slugs
            ):
                suffix += 1
            slug = f"{base_slug}_{suffix}"[:64]

    row = MeetingTemplate(
        user_id=user.id,
        slug=slug,
        name=name,
        description=description,
        instructions=instructions,
    )
    session.add(row)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise AppError("E-GEN-03", 422, fields=["slug"]) from exc
    await session.commit()
    await session.refresh(row)
    return _to_out(row, 0)


@router.get("/{template_id}", response_model=TemplateOut)
async def get_template(
    template_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> TemplateOut:
    row = await session.scalar(
        select(MeetingTemplate).where(
            MeetingTemplate.id == template_id, MeetingTemplate.user_id == user.id
        )
    )
    if not row:
        raise AppError("E-GEN-02", 404)
    counts = await _counts_by_template(session, user)
    return _to_out(row, counts.get(row.slug, 0))


@router.patch("/{template_id}", response_model=TemplateOut)
async def update_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> TemplateOut:
    row = await session.scalar(
        select(MeetingTemplate).where(
            MeetingTemplate.id == template_id, MeetingTemplate.user_id == user.id
        )
    )
    if not row:
        raise AppError("E-GEN-02", 404)

    if body.name is not None:
        cleaned_name = " ".join(body.name.split())
        if not cleaned_name:
            raise AppError("E-GEN-03", 422, fields=["name"])
        row.name = cleaned_name
    if body.description is not None:
        row.description = " ".join(body.description.split())
    if body.instructions is not None:
        cleaned_inst = body.instructions.strip()
        if len(cleaned_inst) < 10:
            raise AppError("E-GEN-03", 422, fields=["instructions"])
        row.instructions = cleaned_inst

    row.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(row)
    counts = await _counts_by_template(session, user)
    return _to_out(row, counts.get(row.slug, 0))


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
) -> Response:
    row = await session.scalar(
        select(MeetingTemplate).where(
            MeetingTemplate.id == template_id, MeetingTemplate.user_id == user.id
        )
    )
    if not row:
        raise AppError("E-GEN-02", 404)
    await session.delete(row)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
