"""Deterministic due-date resolution from the meeting date (BR-08, FSD §4, ADR-007).

The ONLY place relative dates become calendar dates. Anything not clearly resolvable to exactly
one date → due_date=None, needs_review=True (the original words are kept by the caller).
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = {
    m: i + 1
    for i, names in enumerate(
        [
            ("january", "jan"),
            ("february", "feb"),
            ("march", "mar"),
            ("april", "apr"),
            ("may",),
            ("june", "jun"),
            ("july", "jul"),
            ("august", "aug"),
            ("september", "sep", "sept"),
            ("october", "oct"),
            ("november", "nov"),
            ("december", "dec"),
        ]
    )
    for m in names
}

_WD = "|".join(WEEKDAYS)
_MON = "|".join(sorted(MONTHS, key=len, reverse=True))
_LEAD = r"(?:(?:by|on|due|due on)\s+)?(?:(?:the\s+)?end\s+of\s+(?:the\s+)?day\s+)?"
_TAIL = r"(?:\s+(?:morning|afternoon|evening|night|eod|cob|end\s+of\s+(?:the\s+)?day))?"

_TODAY = re.compile(rf"^{_LEAD}(?:today|tonight){_TAIL}$")
_TOMORROW = re.compile(rf"^{_LEAD}tomorrow{_TAIL}$")
_WEEKDAY = re.compile(rf"^{_LEAD}(?:this\s+)?({_WD}){_TAIL}$")
_DAY_MONTH = re.compile(
    rf"^{_LEAD}(?:({_WD})\s+)?(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MON})(?:\s+(\d{{4}}))?{_TAIL}$"
)
_MONTH_DAY = re.compile(
    rf"^{_LEAD}(?:({_WD})\s+)?({_MON})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+(\d{{4}}))?{_TAIL}$"
)
_ISO = re.compile(rf"^{_LEAD}(\d{{4}})-(\d{{2}})-(\d{{2}}){_TAIL}$")
_NUMERIC = re.compile(rf"^{_LEAD}(\d{{1,2}})[/.-](\d{{1,2}})(?:[/.-](\d{{2}}|\d{{4}}))?{_TAIL}$")


@dataclass(frozen=True)
class DueDate:
    due_date: date | None
    needs_review: bool


UNRESOLVED = DueDate(None, True)


def _normalise(text: str) -> str:
    t = text.lower().strip()
    t = re.sub(r"[,.!?;:]+(?=\s|$)", "", t)  # trailing punctuation, keep 25/11 and 2026-11-30
    return re.sub(r"\s+", " ", t).strip()


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _with_year(month: int, day: int, year: int | None, anchor: date) -> date | None:
    if year is not None:
        return _safe_date(year, month, day)
    candidate = _safe_date(anchor.year, month, day)
    if candidate is None:
        return None
    if candidate < anchor - timedelta(days=30):  # already past by more than 30 days
        return _safe_date(anchor.year + 1, month, day)
    return candidate


def _check_weekday(d: date | None, weekday: str | None) -> DueDate:
    if d is None:
        return UNRESOLVED
    if weekday and WEEKDAYS[d.weekday()] != weekday:
        return DueDate(d, True)  # the words contradict each other
    return DueDate(d, False)


def resolve_due_date(text: str | None, anchor: date) -> DueDate:
    if not text or not text.strip():
        return UNRESOLVED
    t = _normalise(text)

    if _TODAY.match(t):
        return DueDate(anchor, False)
    if _TOMORROW.match(t):
        return DueDate(anchor + timedelta(days=1), False)

    if m := _WEEKDAY.match(t):
        target = WEEKDAYS.index(m.group(1))
        delta = (target - anchor.weekday()) % 7
        if delta == 0:  # same weekday as the meeting: today or next week? ambiguous
            return UNRESOLVED
        return DueDate(anchor + timedelta(days=delta), False)

    if m := _DAY_MONTH.match(t):
        wd, day, mon, year = m.groups()
        d = _with_year(MONTHS[mon], int(day), int(year) if year else None, anchor)
        return _check_weekday(d, wd)
    if m := _MONTH_DAY.match(t):
        wd, mon, day, year = m.groups()
        d = _with_year(MONTHS[mon], int(day), int(year) if year else None, anchor)
        return _check_weekday(d, wd)
    if m := _ISO.match(t):
        return _check_weekday(_safe_date(int(m[1]), int(m[2]), int(m[3])), None)
    if m := _NUMERIC.match(t):
        a, b, y = int(m[1]), int(m[2]), m[3]
        year = (int(y) + 2000 if len(y) == 2 else int(y)) if y else None
        dd_mm = _with_year(b, a, year, anchor)  # India: dd/mm
        mm_dd = _with_year(a, b, year, anchor)
        if dd_mm is None:
            return UNRESOLVED
        ambiguous = mm_dd is not None and mm_dd != dd_mm
        return DueDate(dd_mm, ambiguous)

    return UNRESOLVED  # "next week", "next Friday", "soon", "before Friday", ...
