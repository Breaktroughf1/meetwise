"""Analysis pipeline (docs/08 §5.2, demo: single call, no chunking — DD-03).

LLM call → Pydantic validation (+ repair retry) → code-side checks that the LLM cannot override:
evidence fuzzy-match, deterministic date resolution, owner-in-transcript check, low confidence →
needs_review. Code never invents an owner or a date (CLAUDE.md rule 3).
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import date

from pydantic import ValidationError

from app.schemas.analysis import MeetingAnalysis
from app.services.date_resolver import resolve_due_date
from app.services.evidence import verify_evidence
from app.services.prompts import PromptSegment, build_messages, load_prompt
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


def owner_in_meeting(owner: str, corpus_tokens: set[str]) -> bool:
    tokens = _name_tokens(owner)
    return bool(tokens) and tokens <= corpus_tokens


def check_analysis(
    analysis: MeetingAnalysis,
    *,
    segments: list[PromptSegment],
    participants: list[str],
    meeting_date: date,
) -> tuple[list[CheckedDecision], list[CheckedActionItem]]:
    texts = [s.text for s in segments]
    corpus = _name_tokens(" ".join(texts + [s.speaker or "" for s in segments] + participants))

    decisions = []
    for d in analysis.decisions:
        ev = verify_evidence(d.evidence, texts, d.segment_idx)
        decisions.append(
            CheckedDecision(
                d.decision.strip(), d.evidence, ev.segment_idx, needs_review=not ev.verified
            )
        )

    items = []
    for a in analysis.action_items:
        review = a.needs_review or a.confidence == "low"  # BR-12
        ev = verify_evidence(a.evidence, texts, a.segment_idx)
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


async def run_analysis(
    llm: LLMProvider,
    *,
    title: str,
    meeting_date: date,
    participants: list[str],
    segments: list[PromptSegment],
    max_repairs: int = MAX_REPAIRS,
) -> AnalysisOutcome:
    template = load_prompt()
    system, user = build_messages(
        template,
        title=title,
        meeting_date=meeting_date,
        participants=participants,
        segments=segments,
    )
    tokens_in = tokens_out = calls = 0
    message = user
    for attempt in range(max_repairs + 1):
        result = await llm.generate_json(system, message, MeetingAnalysis)
        calls += 1
        tokens_in += result.input_tokens or 0
        tokens_out += result.output_tokens or 0
        try:
            analysis = MeetingAnalysis.model_validate_json(result.text)
            break
        except ValidationError as exc:
            log.warning(
                "analysis output invalid",
                extra={
                    "attempt": attempt + 1,
                    "model": result.model,
                    "prompt_version": template.version,
                    "finish_reason": result.finish_reason,
                    "output_chars": len(result.text),
                    "error_detail": _error_summary(exc),
                },
            )
            if attempt == max_repairs:
                raise AnalysisInvalid(_error_summary(exc)) from exc
            message = _repair_message(user, result.text, exc)

    decisions, items = check_analysis(
        analysis, segments=segments, participants=participants, meeting_date=meeting_date
    )
    return AnalysisOutcome(
        overview=analysis.overview.strip(),
        key_points=[t.model_dump() for t in analysis.key_points],
        open_questions=[q.strip() for q in analysis.open_questions if q.strip()],
        decisions=decisions,
        action_items=items,
        model=result.model,
        prompt_version=template.version,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        llm_calls=calls,
    )
