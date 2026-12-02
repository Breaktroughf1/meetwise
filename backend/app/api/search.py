"""Semantic search and questions across meetings (SRCH-01, SRCH-02; S-13 "Ask")."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import get_user_session
from app.core.errors import AppError
from app.core.limits import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.services import providers, semantic
from app.services.providers.base import ProviderError

router = APIRouter(tags=["search"])


class HitOut(BaseModel):
    meeting_id: uuid.UUID
    title: str
    meeting_date: date
    segment_idx: int
    start_ms: int | None
    speaker: str | None
    text: str
    score: float


class SearchResults(BaseModel):
    items: list[HitOut]


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class AnswerOut(BaseModel):
    found: bool
    answer: str
    citations: list[HitOut]
    prompt_version: str


def _out(h: semantic.Hit) -> HitOut:
    return HitOut(**h.__dict__)


@router.get(
    "/search",
    response_model=SearchResults,
    dependencies=[Depends(rate_limit("semantic", 120, 3600))],
)
async def semantic_search(
    q: str = Query(min_length=2, max_length=200),
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
    settings: Settings = Depends(get_settings),
) -> SearchResults:
    """SRCH-01: the transcript moments closest in meaning to `q`, from meetings the user can see."""
    try:
        hits = await semantic.search(session, q.strip(), providers.get_embedding_provider(settings))
    except semantic.SemanticUnavailable as exc:
        raise AppError("E-GEN-04", 409) from exc
    except ProviderError as exc:
        raise AppError("E-AI-02", 503) from exc
    return SearchResults(items=[_out(h) for h in hits])


@router.post("/ask", response_model=AnswerOut, dependencies=[Depends(rate_limit("ask", 30, 3600))])
async def ask(
    body: AskIn,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session, scope="function"),
    settings: Settings = Depends(get_settings),
) -> AnswerOut:
    """SRCH-02: an answer only from the user's meeting excerpts, with verified citations, or
    found=false. The question is never logged."""
    try:
        answer = await semantic.ask(
            session,
            body.question.strip(),
            providers.get_embedding_provider(settings),
            providers.get_llm_provider(settings),
        )
    except semantic.SemanticUnavailable as exc:
        raise AppError("E-GEN-04", 409) from exc
    except ProviderError as exc:
        raise AppError("E-AI-02", 503) from exc
    return AnswerOut(
        found=answer.found,
        answer=answer.answer,
        citations=[_out(h) for h in answer.citations],
        prompt_version=answer.prompt_version,
    )
