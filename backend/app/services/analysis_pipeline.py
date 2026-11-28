"""Analysis pipeline (docs/08 §5.2): one call, or chunk + combine for long meetings (AI-08).

LLM call → Pydantic validation (+ repair retry) → code-side checks that the LLM cannot override:
evidence fuzzy-match, deterministic date resolution, owner-in-transcript check, low confidence →
needs_review. Code never invents an owner or a date (CLAUDE.md rule 3).
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import date

from pydantic import BaseModel, ValidationError

from app.schemas.analysis import CombinedNotes, MeetingAnalysis
from app.services.chunking import limits_for, merged_analysis, plan_chunks
from app.services.date_resolver import resolve_due_date
from app.services.evidence import THRESHOLD as EVIDENCE_THRESHOLD
from app.services.evidence import verify_evidence
from app.services.prompts import (
    COMBINE_PROMPT,
    PromptSegment,
    build_combine_messages,
    build_messages,
    load_prompt,
)
from app.services.providers.base import LLMProvider

log = logging.getLogger("meetwise.analysis")
MAX_REPAIRS = 1  # demo: 1 repair retry (docs/08 §5.2 pass 3)
NOT_A_PERSON = {"meetwise", "ai", "assistant", "the assistant", "system"}


class AnalysisInvalid(Exception):
    """The LLM did not return schema-valid JSON after the repair retries (E-AI-01)."""


@dataclass
class CheckedDecision:
    decision_text: str
    evidence: str
    segment_idx: int | None
    needs_review: bool


@dataclass
class CheckedActionItem:
    task_text: str
    owner: str | None
    due_date: date | None
    due_date_text: str | None
    evidence: str
    segment_idx: int | None
    confidence: str
    needs_review: bool


@dataclass
class AnalysisOutcome:
    overview: str
    key_points: list[dict[str, object]]
    open_questions: list[str]
    decisions: list[CheckedDecision]
    action_items: list[CheckedActionItem]
    model: str
    prompt_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    llm_calls: int = 0
    extra: dict[str, object] = field(default_factory=dict)
    # The model's merged output before the code checks: the evaluation scores it as the
    # no-verification baseline and re-checks it at other thresholds. Never stored.
    raw: MeetingAnalysis | None = None


def _error_summary(exc: ValidationError) -> str:
    """Locations and error types only — never the (possibly content-bearing) input values."""
    parts = [f"{'.'.join(str(p) for p in e['loc']) or '<root>'}: {e['type']}" for e in exc.errors()]
    return "; ".join(parts[:20])


def _repair_message(user: str, raw: str, exc: ValidationError) -> str:
    return (
        f"{user}\n\nYour previous reply was not valid JSON for the required schema.\n"
        f"Problems: {_error_summary(exc)}\n"
        f"Previous reply:\n<previous_reply>\n{raw[:20000]}\n</previous_reply>\n"
        "Return only the corrected JSON."
    )


def _name_tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z][a-z'-]+", text.lower()))


_CAPITALISED = re.compile(r"\b[A-Z][a-zA-Z'-]+")
_GROUPS = {"team", "everyone", "everybody", "all", "someone", "somebody", "anyone", "we", "us"}


def name_corpus(segments: list[PromptSegment], participants: list[str]) -> set[str]:
    """Words that can be part of a person's name (AUD-04): speaker labels, the declared
    participants, and capitalised words in the transcript. Every lower-case transcript word used
    to count, so "the team" or "the pricing page" passed as an owner."""
    names = [s.speaker or "" for s in segments] + participants
    capitalised = [w for s in segments for w in _CAPITALISED.findall(s.text)]
    return _name_tokens(" ".join(names + capitalised)) - _GROUPS


def owner_in_meeting(owner: str, corpus_tokens: set[str]) -> bool:
    tokens = _name_tokens(owner) - {"the"}
    return bool(tokens) and tokens <= corpus_tokens


def check_analysis(
    analysis: MeetingAnalysis,
    *,
    segments: list[PromptSegment],
    participants: list[str],
    meeting_date: date,
    evidence_threshold: float = EVIDENCE_THRESHOLD,
) -> tuple[list[CheckedDecision], list[CheckedActionItem]]:
    texts = [s.text for s in segments]
    corpus = name_corpus(segments, participants)

    decisions = []
    for d in analysis.decisions:
        ev = verify_evidence(d.evidence, texts, d.segment_idx, threshold=evidence_threshold)
        decisions.append(
            CheckedDecision(
                d.decision.strip(), d.evidence, ev.segment_idx, needs_review=not ev.verified
            )
        )

    items = []
    for a in analysis.action_items:
        review = a.needs_review or a.confidence == "low"  # BR-12
        ev = verify_evidence(a.evidence, texts, a.segment_idx, threshold=evidence_threshold)
        review = review or not ev.verified  # BR-11

        owner = (a.owner or "").strip() or None
        if owner and owner.lower() in NOT_A_PERSON:
            owner = None  # e.g. a speaker addressing "MeetWise" is not an assignment
        if owner is None or not owner_in_meeting(owner, corpus):
            review = True  # BR-09: unknown or unverifiable owner

        text = (a.due_date_text or "").strip() or None
        resolved = resolve_due_date(text, meeting_date)
        if resolved.due_date is not None:
            due, review = resolved.due_date, review or resolved.needs_review
        elif a.due_date is not None and text is None:
            due, review = a.due_date, True  # LLM date without its words: keep, but review
        else:
            due, review = None, True  # relative/vague/missing: never trust an LLM-computed date

        items.append(
            CheckedActionItem(
                a.task.strip(), owner, due, text, a.evidence, ev.segment_idx, a.confidence, review
            )
        )
    return decisions, items


async def _generate_valid[M: BaseModel](
    llm: LLMProvider,
    system: str,
    user: str,
    schema: type[M],
    *,
    prompt_version: str,
    max_repairs: int,
    usage: dict[str, int],
) -> tuple[M, str]:
    """One schema-constrained call plus up to `max_repairs` repair calls (docs/08 §5.2 pass 3).
    Adds token counts and calls to `usage`; returns the parsed output and the model used."""
    message = user
    for attempt in range(max_repairs + 1):
        result = await llm.generate_json(system, message, schema)
        usage["calls"] += 1
        usage["input"] += result.input_tokens or 0
        usage["output"] += result.output_tokens or 0
        try:
            return schema.model_validate_json(result.text), result.model
        except ValidationError as exc:
            log.warning(
                "analysis output invalid",
                extra={
                    "attempt": attempt + 1,
                    "model": result.model,
                    "prompt_version": prompt_version,
                    "finish_reason": result.finish_reason,
                    "output_chars": len(result.text),
                    "error_detail": _error_summary(exc),
                },
            )
            if attempt == max_repairs:
                raise AnalysisInvalid(_error_summary(exc)) from exc
            message = _repair_message(user, result.text, exc)
    raise AssertionError("unreachable")


def chunks_for(
    segments: list[PromptSegment], llm: LLMProvider | None = None
) -> list[list[PromptSegment]]:
    """The one place chunking meets a provider: chunks sized to its context window (AUD-02)."""
    threshold, size = limits_for(getattr(llm, "context_tokens", None))
    return plan_chunks(segments, threshold=threshold, chunk_tokens=size)


def planned_calls(segments: list[PromptSegment], llm: LLMProvider | None = None) -> int:
    """LLM calls a meeting needs without repairs: one per chunk, plus the combine step."""
    n = len(chunks_for(segments, llm))
    return n + (1 if n > 1 else 0)


def _part_note(i: int, n: int, chunk: list[PromptSegment]) -> str:
    return (
        f"This transcript is part {i} of {n} of a longer meeting (segments {chunk[0].idx}"
        f" to {chunk[-1].idx}; indices are from the full transcript). Parts overlap slightly."
        " Summarise and extract only what this part supports."
    )


def _partial_notes_text(parts: list[MeetingAnalysis]) -> str:
    blocks = []
    for i, p in enumerate(parts, 1):
        topics = "\n".join(
            f"- {t.topic}: " + " | ".join(" ".join(pt.split()) for pt in t.points)
            for t in p.key_points
        )
        blocks.append(
            f"Part {i} overview: {' '.join(p.overview.split())}\nPart {i} topics:\n{topics}"
        )
    return "\n\n".join(blocks)


async def run_analysis(
    llm: LLMProvider,
    *,
    title: str,
    meeting_date: date,
    participants: list[str],
    segments: list[PromptSegment],
    template_type: str = "general",
    custom_template_name: str | None = None,
    custom_template_instructions: str | None = None,
    max_repairs: int = MAX_REPAIRS,
) -> AnalysisOutcome:
    """Single call for most meetings; chunk + combine + code merge for long ones (AI-08)."""
    template = load_prompt()
    usage = {"calls": 0, "input": 0, "output": 0}
    chunks = chunks_for(segments, llm)
    details = {"title": title, "meeting_date": meeting_date, "participants": participants}

    parts: list[MeetingAnalysis] = []
    model = llm.model
    for i, chunk in enumerate(chunks, 1):
        note = _part_note(i, len(chunks), chunk) if len(chunks) > 1 else ""
        system, user = build_messages(
            template,
            segments=chunk,
            part_note=note,
            template_type=template_type,
            custom_template_name=custom_template_name,
            custom_template_instructions=custom_template_instructions,
            **details,
        )
        part, model = await _generate_valid(
            llm,
            system,
            user,
            MeetingAnalysis,
            prompt_version=template.version,
            max_repairs=max_repairs,
            usage=usage,
        )
        parts.append(part)

    prompt_version = template.version
    if len(parts) == 1:
        analysis = parts[0]
    else:
        combine = load_prompt(COMBINE_PROMPT)
        system, user = build_combine_messages(
            combine,
            partial_notes=_partial_notes_text(parts),
            template_type=template_type,
            custom_template_name=custom_template_name,
            custom_template_instructions=custom_template_instructions,
            **details,
        )
        combined, model = await _generate_valid(
            llm,
            system,
            user,
            CombinedNotes,
            prompt_version=combine.version,
            max_repairs=max_repairs,
            usage=usage,
        )
        analysis = merged_analysis(parts, combined.overview, combined.key_points)
        prompt_version = f"{template.version}+{combine.version}"
        log.info("long meeting analysed in parts", extra={"chunks": len(parts)})

    decisions, items = check_analysis(
        analysis, segments=segments, participants=participants, meeting_date=meeting_date
    )
    return AnalysisOutcome(
        overview=analysis.overview.strip(),
        key_points=[t.model_dump() for t in analysis.key_points],
        open_questions=[q.strip() for q in analysis.open_questions if q.strip()],
        decisions=decisions,
        action_items=items,
        model=model,
        prompt_version=prompt_version,
        input_tokens=usage["input"],
        output_tokens=usage["output"],
        llm_calls=usage["calls"],
        extra={"chunks": len(parts)},
        raw=analysis,
    )
