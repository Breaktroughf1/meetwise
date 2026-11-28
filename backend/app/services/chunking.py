"""Long meetings (AI-08, docs/08 §5.2 pass 1): split a transcript into overlapping chunks at
segment boundaries, and merge the per-chunk analyses. Pure functions; no I/O.

Token counts are estimates (about 4 characters per token for English text with Gemini models);
the thresholds have generous headroom below the models' context windows.
"""

from rapidfuzz import fuzz, utils

from app.schemas.analysis import ActionItem, Decision, MeetingAnalysis, Topic
from app.services.prompts import PromptSegment

CHUNK_THRESHOLD_TOKENS = 25_000  # below this the whole transcript goes in one call
CHUNK_TOKENS = 12_000
OVERLAP_TOKENS = 1_000
CHARS_PER_TOKEN = 4
DUPLICATE_SIMILARITY = 90  # BR-14 / docs/08 §5.2: de-duplicate at text similarity >= 0.9
LINE_OVERHEAD_CHARS = 16  # "[idx] [mm:ss] Speaker: " prefix of each prompt line
# AUD-02: room kept free in a provider's context window for the system prompt and meeting details,
# and for the JSON reply. A local model with a small window (Ollama num_ctx=16384) would otherwise
# get a single 16k to 25k-token prompt that the runtime truncates without raising an error.
# The reserve covers the largest prompt (rules, built-in guidance, a 4,000-character custom
# template, title and participants: about 1,760 tokens) with margin for the 4-chars-per-token
# estimate.
PROMPT_RESERVE_TOKENS = 2_500
OUTPUT_RESERVE_TOKENS = 3_000  # providers with a small window cap the reply to this (num_predict)


def limits_for(context_tokens: int | None) -> tuple[int, int]:
    """(threshold, chunk size) for a provider. None = large hosted context: the defaults."""
    if context_tokens is None:
        return CHUNK_THRESHOLD_TOKENS, CHUNK_TOKENS
    usable = context_tokens - PROMPT_RESERVE_TOKENS - OUTPUT_RESERVE_TOKENS
    if usable <= 2 * OVERLAP_TOKENS:
        raise ValueError(f"context window of {context_tokens} tokens is too small")
    threshold = min(CHUNK_THRESHOLD_TOKENS, usable)
    return threshold, min(CHUNK_TOKENS, threshold)


def estimate_tokens(segments: list[PromptSegment]) -> int:
    chars = sum(len(s.text) + len(s.speaker or "") + LINE_OVERHEAD_CHARS for s in segments)
    return -(-chars // CHARS_PER_TOKEN)


def plan_chunks(
    segments: list[PromptSegment],
    *,
    threshold: int = CHUNK_THRESHOLD_TOKENS,
    chunk_tokens: int = CHUNK_TOKENS,
    overlap_tokens: int = OVERLAP_TOKENS,
) -> list[list[PromptSegment]]:
    """One chunk when the transcript fits under `threshold`; otherwise chunks of about
    `chunk_tokens`, each starting with about `overlap_tokens` of the previous chunk's tail so a
    commitment spoken across a boundary is seen whole at least once. Every segment is in at
    least one chunk (nothing is truncated); a single over-long segment becomes its own chunk."""
    if not segments or estimate_tokens(segments) <= threshold:
        return [list(segments)]
    sizes = [estimate_tokens([s]) for s in segments]
    chunks: list[list[PromptSegment]] = []
    start = 0
    while start < len(segments):
        end, used = start, 0
        while end < len(segments) and (end == start or used + sizes[end] <= chunk_tokens):
            used += sizes[end]
            end += 1
        chunks.append(segments[start:end])
        if end >= len(segments):
            break
        # Next chunk starts far enough back to repeat ~overlap_tokens, but always moves forward.
        back, overlap = end, 0
        while back - 1 > start and overlap + sizes[back - 1] <= overlap_tokens:
            back -= 1
            overlap += sizes[back]
        start = back
    return chunks


def _similar(a: str, b: str) -> bool:
    return fuzz.token_sort_ratio(a, b, processor=utils.default_process) >= DUPLICATE_SIMILARITY


def _merge_latest[T](groups: list[list[T]], key) -> list[T]:
    """Concatenate in meeting order; a later near-duplicate replaces the earlier one in place
    (the latest commitment wins when a task is restated, reassigned or changed)."""
    merged: list[T] = []
    for group in groups:
        for item in group:
            for i, existing in enumerate(merged):
                if _similar(key(existing), key(item)):
                    merged[i] = item
                    break
            else:
                merged.append(item)
    return merged


def merge_items(
    parts: list[MeetingAnalysis],
) -> tuple[list[Decision], list[ActionItem], list[str]]:
    decisions = _merge_latest([p.decisions for p in parts], lambda d: d.decision)
    items = _merge_latest([p.action_items for p in parts], lambda a: a.task)
    questions = _merge_latest(
        [[q.strip() for q in p.open_questions if q.strip()] for p in parts], lambda q: q
    )
    return decisions, items, questions


def merged_analysis(
    parts: list[MeetingAnalysis], overview: str, key_points: list[Topic]
) -> MeetingAnalysis:
    """The combined result. Built without the per-call list caps: each part was validated
    against them, and a long meeting may legitimately have more items than one call allows."""
    decisions, items, questions = merge_items(parts)
    return MeetingAnalysis.model_construct(
        overview=overview,
        key_points=key_points,
        decisions=decisions,
        action_items=items,
        open_questions=questions,
    )
