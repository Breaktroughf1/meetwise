"""Date resolver (BR-08, FSD §4, ADR-007). Written before the implementation (CLAUDE.md rule 7)."""

from datetime import date

import pytest

from app.services.date_resolver import resolve_due_date

TUE = date(2026, 11, 10)  # Tuesday — TC-15 anchor
SAT = date(2026, 11, 14)  # Saturday — demo day


@pytest.mark.parametrize(
    ("text", "anchor", "expected"),
    [
        ("by Friday", TUE, date(2026, 11, 13)),  # TC-15
        ("Friday", TUE, date(2026, 11, 13)),
        ("on Friday", TUE, date(2026, 11, 13)),
        ("this Friday", TUE, date(2026, 11, 13)),
        ("by this Friday", TUE, date(2026, 11, 13)),
        ("By Friday.", TUE, date(2026, 11, 13)),
        ("by Friday EOD", TUE, date(2026, 11, 13)),
        ("by Monday", TUE, date(2026, 11, 16)),
        ("by Friday", SAT, date(2026, 11, 20)),  # demo: meeting on Saturday
        ("today", TUE, TUE),
        ("by end of day today", TUE, TUE),
        ("tomorrow", TUE, date(2026, 11, 11)),
        ("by tomorrow", SAT, date(2026, 11, 15)),
        ("tomorrow morning", TUE, date(2026, 11, 11)),
    ],
)
def test_relative_dates_resolve_from_the_meeting_date(text: str, anchor: date, expected: date):
    r = resolve_due_date(text, anchor)
    assert r.due_date == expected
    assert r.needs_review is False


@pytest.mark.parametrize(
    "text",
    [
        "next week sometime",  # TC-16
        "Probably next week sometime",
        "next Friday",  # ambiguous in Indian English usage
        "soon",
        "end of month",
        "sometime",
        "before Friday",
        "ASAP",
        "",
    ],
)
def test_vague_or_ambiguous_dates_stay_null_and_need_review(text: str) -> None:
    r = resolve_due_date(text, TUE)
    assert r.due_date is None
    assert r.needs_review is True


def test_same_weekday_as_meeting_is_ambiguous() -> None:
    r = resolve_due_date("by Tuesday", TUE)
    assert (r.due_date, r.needs_review) == (None, True)


def test_none_text_needs_review() -> None:
    assert resolve_due_date(None, TUE).needs_review is True


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12 November", date(2026, 11, 12)),
        ("by 12th November", date(2026, 11, 12)),
        ("Nov 12", date(2026, 11, 12)),
        ("November 20th", date(2026, 11, 20)),
        ("on 3 Dec", date(2026, 12, 3)),
        ("2026-11-30", date(2026, 11, 30)),
        ("Saturday 14 November", date(2026, 11, 14)),
        ("15 January", date(2027, 1, 15)),  # already past by > 30 days → next year
        ("5 November", date(2026, 11, 5)),  # past by < 30 days → same year
        ("25/11", date(2026, 11, 25)),  # only dd/mm is valid
        ("25/11/2026", date(2026, 11, 25)),
    ],
)
def test_explicit_calendar_dates(text: str, expected: date) -> None:
    r = resolve_due_date(text, TUE)
    assert r.due_date == expected
    assert r.needs_review is False


def test_ambiguous_numeric_date_assumes_dd_mm_but_flags_review() -> None:
    r = resolve_due_date("12/11", TUE)
    assert r.due_date == date(2026, 11, 12)
    assert r.needs_review is True


def test_weekday_that_contradicts_the_date_needs_review() -> None:
    r = resolve_due_date("Friday 14 November", TUE)  # 14 Nov 2026 is a Saturday
    assert r.due_date == date(2026, 11, 14)
    assert r.needs_review is True


def test_invalid_calendar_date_needs_review() -> None:
    r = resolve_due_date("31 November", TUE)
    assert (r.due_date, r.needs_review) == (None, True)
