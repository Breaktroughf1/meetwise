"""Evidence verification (BR-11, AI-12, ADR-008).

A quote is verified if it fuzzy-matches the transcript: RapidFuzz partial_ratio ≥ 85 against a
window of consecutive segments that is at least as long as the quote (so a long invented quote
cannot "match" a short segment like "Sure."). The claimed segment is tried first; otherwise the
best-matching segment is returned so the UI links to the right line.

A quote shorter than MIN_QUOTE_WORDS words is never verified (AUD-03): "Yes." or "Sure." occurs in
almost every meeting, so a match proves nothing about the item it is attached to. The best segment
is still returned for click-to-seek; the item goes to review.
"""

import re
from dataclasses import dataclass

from rapidfuzz import fuzz

THRESHOLD = 85
MAX_WINDOW = 4
MIN_QUOTE_WORDS = 4

_PREFIX = re.compile(
    r"^\s*(?:\[\d+\]\s*)?(?:\[\d{1,2}:\d{2}(?::\d{2})?\]\s*)?"
    r"(?:[A-Za-z][A-Za-z'-]*(?: [A-Za-z][A-Za-z'-]*){0,2}:\s+)?"
)
_QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})


@dataclass(frozen=True)
class EvidenceCheck:
    verified: bool
    segment_idx: int | None
    score: float


def normalise(text: str) -> str:
    t = text.translate(_QUOTES).lower()
    t = re.sub(r"[^\w\s]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _window_match(quote: str, segments: list[str], start: int) -> tuple[float, int]:
    """Score `quote` against segments[start:...]; return (score, index where the match begins)."""
    window, offsets = "", []
    for i in range(start, min(start + MAX_WINDOW, len(segments))):
        offsets.append((len(window) + (1 if window else 0), i))
        window = f"{window} {segments[i]}".strip()
        if len(window) >= len(quote):
            align = fuzz.partial_ratio_alignment(quote, window)
            if align is None:
                return 0.0, start
            seg = next(idx for off, idx in reversed(offsets) if off <= align.dest_start)
            return align.score, seg
    return fuzz.ratio(quote, window), start  # transcript tail shorter than the quote


def verify_evidence(
    quote: str, segments: list[str], claimed_idx: int | None, *, threshold: float = THRESHOLD
) -> EvidenceCheck:
    """`threshold` is a parameter only for the evaluation's sensitivity sweep; the app uses 85."""
    q = normalise(_PREFIX.sub("", quote or ""))
    norm = [normalise(s) for s in segments]
    if not q or not norm:
        return EvidenceCheck(False, claimed_idx, 0.0)
    long_enough = len(q.split()) >= MIN_QUOTE_WORDS

    if claimed_idx is not None and 0 <= claimed_idx < len(norm):
        # The quote may start in the claimed segment or the one before it.
        for start in (claimed_idx, claimed_idx - 1):
            if start >= 0:
                score, _ = _window_match(q, norm, start)
                if score >= threshold:
                    return EvidenceCheck(long_enough, claimed_idx, score)

    best_idx, best = None, 0.0
    for i in range(len(norm)):
        score, seg = _window_match(q, norm, i)
        if score > best:
            best_idx, best = seg, score
    if best >= threshold:
        return EvidenceCheck(long_enough, best_idx, best)
    return EvidenceCheck(False, claimed_idx, best)
