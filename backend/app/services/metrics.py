"""Analytics dashboard (M8): aggregate counts from the content-free events (ENG-03) and the
waitlist (ENG-05). Only totals leave this module: no user hashes, ids or per-user rows. Feeds the
pilot's metrics analysis and the Gate 4 go/no-go (MRD section 7 hypotheses H2 and H4)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text

from app.core.db import service_session

WEEKLY_EVENTS = (
    "signed_up",
    "meeting_created",
    "processing_completed",
    "processing_failed",
    "notes_viewed",
    "export",
)

BY_PROP_SQL = (
    "select coalesce(props ->> cast(:prop as text), 'unknown'), count(*)"
    " from public.analytics_events where event = :event and created_at >= :since group by 1"
)


async def _pairs(s, sql: str, params: dict[str, Any]) -> dict[str, int]:
    return {str(k): int(v) for k, v in (await s.execute(text(sql), params)).all()}


async def compute_metrics(days: int) -> dict[str, Any]:
    p: dict[str, Any] = {"since": datetime.now(UTC) - timedelta(days=days)}
    async with service_session() as s:
        totals = await _pairs(
            s,
            "select event, count(*) from public.analytics_events where created_at >= :since"
            " group by event",
            p,
        )
        weeks_rows = (
            await s.execute(
                text(
                    "select to_char(date_trunc('week', created_at), 'YYYY-MM-DD') as week, event,"
                    " count(*) from public.analytics_events"
                    " where created_at >= :since group by 1, 2 order by 1"
                ),
                p,
            )
        ).all()
        active_rows = await _pairs(
            s,
            "select to_char(date_trunc('week', created_at), 'YYYY-MM-DD'),"
            " count(distinct user_hash) from public.analytics_events"
            " where created_at >= :since and user_hash is not null group by 1",
            p,
        )
        active_users = (
            await s.execute(
                text(
                    "select count(distinct user_hash) from public.analytics_events"
                    " where created_at >= :since and user_hash is not null"
                ),
                p,
            )
        ).scalar_one()

        async def by_prop(event: str, prop: str) -> dict[str, int]:
            return await _pairs(s, BY_PROP_SQL, p | {"event": event, "prop": prop})

        sources = await by_prop("meeting_created", "source_type")
        durations = await by_prop("meeting_created", "duration_bucket")
        exports = await by_prop("export", "format")
        failures = await by_prop("processing_failed", "error_code")
        ratings = await by_prop("feedback", "rating")
        edits = await by_prop("item_edited", "field")
        # Activation: of people who signed up in the window, how many created a meeting.
        signed = (
            await s.execute(
                text(
                    "select count(distinct user_hash),"
                    " count(distinct user_hash) filter (where exists ("
                    "   select 1 from public.analytics_events m"
                    "    where m.user_hash = e.user_hash and m.event = 'meeting_created'))"
                    " from public.analytics_events e"
                    " where e.event = 'signed_up' and e.created_at >= :since"
                    " and e.user_hash is not null"
                ),
                p,
            )
        ).one()
        waitlist = await _pairs(
            s, "select plan || ' ' || billing, count(*) from public.waitlist group by 1", {}
        )

    return build_report(
        days,
        totals=totals,
        weeks_rows=[(str(w), str(e), int(n)) for w, e, n in weeks_rows],
        active_rows=active_rows,
        active_users=int(active_users),
        breakdowns={
            "sources": sources,
            "durations": durations,
            "exports": exports,
            "failures": failures,
            "ratings": ratings,
            "edits": edits,
        },
        activation=(int(signed[0]), int(signed[1])),
        waitlist=waitlist,
    )


def build_report(
    days: int,
    *,
    totals: dict[str, int],
    weeks_rows: list[tuple[str, str, int]],
    active_rows: dict[str, int],
    active_users: int,
    breakdowns: dict[str, dict[str, int]],
    activation: tuple[int, int],
    waitlist: dict[str, int],
) -> dict[str, Any]:
    """Pure: shapes the aggregate rows into the dashboard response."""
    weeks: dict[str, dict[str, int]] = {}
    for week, event, n in weeks_rows:
        if event in WEEKLY_EVENTS:
            weeks.setdefault(week, {e: 0 for e in WEEKLY_EVENTS})[event] = n
    for week in active_rows:
        weeks.setdefault(week, {e: 0 for e in WEEKLY_EVENTS})
    completed = totals.get("processing_completed", 0)
    failed = totals.get("processing_failed", 0)
    return {
        "days": days,
        "totals": totals,
        "active_users": active_users,
        "weekly": [
            {"week": w, "active_users": active_rows.get(w, 0), **counts}
            for w, counts in sorted(weeks.items())
        ],
        "processing": {
            "completed": completed,
            "failed": failed,
            "success_rate": round(completed / (completed + failed), 3)
            if completed + failed
            else None,
            "failures_by_code": breakdowns["failures"],
        },
        "activation": {"signed_up": activation[0], "created_a_meeting": activation[1]},
        "meetings_by_source": breakdowns["sources"],
        "meetings_by_duration": breakdowns["durations"],
        "exports_by_format": breakdowns["exports"],
        "feedback": breakdowns["ratings"],
        "item_edits_by_field": breakdowns["edits"],
        "trust": {
            "confirmed": totals.get("item_confirmed", 0),
            "edited": totals.get("item_edited", 0),
            "deleted": totals.get("item_deleted", 0),
        },
        "waitlist": waitlist,
    }
