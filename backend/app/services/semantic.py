"""Semantic search and questions across meetings (SRCH-01, SRCH-02).

Embeddings are computed in the worker after each analysis (best effort: a failure is logged and
never fails the meeting). Search and Ask run in the user's session, so RLS limits results to the
meetings they can see (own + workspaces). Ask answers only from retrieved excerpts, and every
citation is verified against its excerpt (services/evidence.py) before it is shown.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import service_session
from app.models import Meeting, TranscriptSegment
from app.services.evidence import verify_evidence
from app.services.prompts import _defang, _fill, _mmss, load_prompt
from app.services.providers.base import LLMProvider, ProviderError
from app.services.providers.embeddings import EmbeddingProvider

log = logging.getLogger("meetwise.semantic")
QA_PROMPT = "qa-v1.0"
SEARCH_LIMIT = 20
ASK_EXCERPTS = 12


class SemanticUnavailable(Exception):
    """The database has no pgvector (segment_embeddings missing)."""


def vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in vec) + "]"


async def available(session: AsyncSession) -> bool:
    return bool(await session.scalar(text("select to_regclass('public.segment_embeddings')")))


async def embed_meeting(meeting_id: uuid.UUID, provider: EmbeddingProvider) -> int:
    """(Re)compute the embeddings of a meeting's current transcript. Returns the count."""
    async with service_session() as s:
        if not await available(s):
            return 0
        rows = (
            await s.execute(
                select(TranscriptSegment.idx, TranscriptSegment.speaker, TranscriptSegment.text)
                .where(TranscriptSegment.meeting_id == meeting_id)
                .order_by(TranscriptSegment.idx)
            )
        ).all()
    if not rows:
        return 0
    vectors = await provider.embed(
        [f"{speaker}: {body}" if speaker else body for _, speaker, body in rows], task="document"
    )
    async with service_session() as s:
        await s.execute(text("select set_config('search_path', 'public, extensions', true)"))
        await s.execute(
            text("delete from public.segment_embeddings where meeting_id = :m"), {"m": meeting_id}
        )
        await s.execute(
            text(
                "insert into public.segment_embeddings (meeting_id, segment_idx, embedding, model)"
                " values (:m, :i, cast(:v as vector), :model)"
            ),
            [
                {"m": meeting_id, "i": idx, "v": vector_literal(vec), "model": provider.model}
                for (idx, _, _), vec in zip(rows, vectors, strict=True)
            ],
        )
    return len(rows)


@dataclass(frozen=True)
class Hit:
    meeting_id: uuid.UUID
    title: str
    meeting_date: date
    segment_idx: int
    start_ms: int | None
    speaker: str | None
    text: str
    score: float  # 1 - cosine distance


async def search(
    session: AsyncSession, query: str, provider: EmbeddingProvider, *, limit: int = SEARCH_LIMIT
) -> list[Hit]:
    if not await available(session):
        raise SemanticUnavailable
    [qvec] = await provider.embed([query], task="query")
    nearest = (
        await session.execute(
            text("select meeting_id, segment_idx, distance from public.semantic_segments(:q, :k)"),
            {"q": vector_literal(qvec), "k": limit},
        )
    ).all()
    if not nearest:
        return []
    ids = {r.meeting_id for r in nearest}
    meetings = {
        m.id: m
        for m in (await session.execute(select(Meeting).where(Meeting.id.in_(ids)))).scalars()
    }
    segs = {
        (s.meeting_id, s.idx): s
        for s in (
            await session.execute(
                select(TranscriptSegment).where(TranscriptSegment.meeting_id.in_(ids))
            )
        ).scalars()
    }
    hits = []
    for r in nearest:
        m, seg = meetings.get(r.meeting_id), segs.get((r.meeting_id, r.segment_idx))
        if m is None or seg is None:
            continue
        names = m.speaker_names or {}
        hits.append(
            Hit(
                meeting_id=m.id,
                title=m.title,
                meeting_date=m.meeting_date,
                segment_idx=seg.idx,
                start_ms=seg.start_ms,
                speaker=names.get(seg.speaker, seg.speaker) if seg.speaker else None,
                text=seg.text,
                score=round(1.0 - float(r.distance), 4),
            )
        )
    return hits


class Citation(BaseModel):
    excerpt: int = Field(ge=1, le=ASK_EXCERPTS)
    quote: str = Field(max_length=200)


class QAAnswer(BaseModel):
    found: bool
    answer: str = Field(max_length=1200)
    citations: list[Citation] = Field(max_length=6)


@dataclass(frozen=True)
class Answer:
    found: bool
    answer: str
    citations: list[Hit]
    prompt_version: str


def build_qa_messages(question: str, hits: list[Hit]) -> tuple[str, str]:
    template = load_prompt(QA_PROMPT)
    excerpts = "\n".join(
        f"[{n}] ({_defang(' '.join(h.title.split()))}, {h.meeting_date.isoformat()},"
        f" {_mmss(h.start_ms)}) {_defang(h.speaker or 'Unknown')}: {_defang(h.text)}"
        for n, h in enumerate(hits, 1)
    )
    user = _fill(
        template.user, {"question": _defang(" ".join(question.split())), "excerpts": excerpts}
    )
    return template.system, user


async def ask(
    session: AsyncSession, question: str, embedder: EmbeddingProvider, llm: LLMProvider
) -> Answer:
    hits = await search(session, question, embedder, limit=ASK_EXCERPTS)
    version = load_prompt(QA_PROMPT).version
    if not hits:
        return Answer(False, "", [], version)
    system, user = build_qa_messages(question, hits)
    result = await llm.generate_json(system, user, QAAnswer)
    try:
        parsed = QAAnswer.model_validate_json(result.text)
    except ValidationError:
        log.warning("qa output invalid", extra={"prompt_version": version})
        return Answer(False, "", [], version)
    cited: list[Hit] = []
    for c in parsed.citations:
        hit = hits[c.excerpt - 1] if c.excerpt <= len(hits) else None
        if hit and verify_evidence(c.quote, [hit.text], 0).verified and hit not in cited:
            cited.append(hit)
    if not parsed.found or not parsed.answer.strip() or not cited:
        return Answer(False, "", [], version)  # unsupported answers are never shown (SRCH-02)
    return Answer(True, parsed.answer.strip(), cited, version)


__all__ = [
    "Answer",
    "Hit",
    "ProviderError",
    "SemanticUnavailable",
    "ask",
    "embed_meeting",
    "search",
]
