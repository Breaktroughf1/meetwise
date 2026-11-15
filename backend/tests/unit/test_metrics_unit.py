"""M8 analytics dashboard: report shaping (pure)."""

from app.services.metrics import build_report

EMPTY = {k: {} for k in ("sources", "durations", "exports", "failures", "ratings", "edits")}


def test_report_shapes_weeks_rates_and_breakdowns() -> None:
    r = build_report(
        30,
        totals={"processing_completed": 3, "processing_failed": 1, "item_confirmed": 5},
        weeks_rows=[("2026-11-09", "meeting_created", 4), ("2026-11-09", "share_link_created", 9)],
        active_rows={"2026-11-09": 3, "2026-11-02": 1},
        active_users=4,
        breakdowns=EMPTY | {"sources": {"audio": 4}},
        activation=(2, 1),
        waitlist={"pro monthly": 1},
    )
    assert r["processing"]["success_rate"] == 0.75
    assert [w["week"] for w in r["weekly"]] == ["2026-11-02", "2026-11-09"]
    last = r["weekly"][-1]
    assert last["meeting_created"] == 4 and last["active_users"] == 3
    assert "share_link_created" not in last  # only the weekly events
    assert r["weekly"][0]["meeting_created"] == 0
    assert r["trust"] == {"confirmed": 5, "edited": 0, "deleted": 0}
    assert r["meetings_by_source"] == {"audio": 4}
    assert r["activation"] == {"signed_up": 2, "created_a_meeting": 1}


def test_no_processing_means_no_rate() -> None:
    r = build_report(
        7,
        totals={},
        weeks_rows=[],
        active_rows={},
        active_users=0,
        breakdowns=EMPTY,
        activation=(0, 0),
        waitlist={},
    )
    assert r["processing"]["success_rate"] is None and r["weekly"] == []
