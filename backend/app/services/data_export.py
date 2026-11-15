"""PRV-03 Download my data: everything the user owns, as one JSON document.

Covers the profile and every meeting the user created (in their own space or a workspace), with
its transcript (current and original text), current notes, decisions, tasks, the user's feedback
and share-link metadata (never the link tokens, which are not stored). Meetings owned by other
workspace members are theirs, not part of this export. Runs in the user's RLS session, and every
query is also filtered by the user's id.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

FORMAT = "meetwise-export/1"


def _plain(value: Any) -> Any:
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    return value


async def _rows(session: AsyncSession, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    result = await session.execute(text(sql), params)
    return [{k: _plain(v) for k, v in row.items()} for row in result.mappings()]


def _by_meeting(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        out.setdefault(row.pop("meeting_id"), []).append(row)
    return out


async def build_export(session: AsyncSession, user_id: uuid.UUID, email: str | None) -> dict:
    p = {"u": user_id}
    profile = (
        await _rows(
            session,
            "select display_name, created_at, audio_retention_days, reminders_enabled"
            " from public.profiles where id = :u",
            p,
        )
    )[0]
    meetings = await _rows(
        session,
        """select m.id, m.title, m.meeting_date, m.participants, m.vocabulary as terms,
                  w.name as workspace, m.source_type, m.original_filename, m.duration_seconds,
                  m.status, m.speaker_names, m.is_sample, m.consent_confirmed_at, m.processed_at,
                  m.audio_deleted_at, m.created_at
             from public.meetings m left join public.workspaces w on w.id = m.workspace_id
            where m.user_id = :u order by m.meeting_date, m.created_at""",
        p,
    )
    segments = _by_meeting(
        await _rows(
            session,
            "select meeting_id::text, idx, start_ms, end_ms, speaker, text, original_text"
            " from public.transcript_segments where"
            " meeting_id in (select id from public.meetings where user_id = :u)"
            " order by meeting_id, idx",
            p,
        )
    )
    notes = _by_meeting(
        await _rows(
            session,
            "select meeting_id::text, overview, key_points, open_questions, edited_sections,"
            " model, prompt_version, created_at"
            " from public.analyses where is_current and"
            " meeting_id in (select id from public.meetings where user_id = :u)",
            p,
        )
    )
    decisions = _by_meeting(
        await _rows(
            session,
            "select meeting_id::text, decision_text, evidence, segment_idx, needs_review,"
            " confirmed, edited_by_user, source, created_at"
            " from public.decisions where"
            " meeting_id in (select id from public.meetings where user_id = :u)"
            " order by meeting_id, created_at",
            p,
        )
    )
    tasks = _by_meeting(
        await _rows(
            session,
            "select meeting_id::text, task_text, owner, due_date, due_date_text, status, evidence,"
            " segment_idx, confidence, needs_review, confirmed, edited_by_user, source, created_at"
            " from public.action_items where"
            " meeting_id in (select id from public.meetings where user_id = :u)"
            " order by meeting_id, created_at",
            p,
        )
    )
    feedback = _by_meeting(
        await _rows(
            session,
            "select meeting_id::text, case rating when 1 then 'up' else 'down' end as rating,"
            " comment, created_at from public.feedback where user_id = :u",
            p,
        )
    )
    shares = _by_meeting(
        await _rows(
            session,
            "select meeting_id::text, created_at, expires_at, revoked_at"
            " from public.share_links where"
            " meeting_id in (select id from public.meetings where user_id = :u)"
            " order by meeting_id, created_at",
            p,
        )
    )
    waitlist = await _rows(
        session,
        "select plan, billing, note, created_at from public.waitlist where user_id = :u",
        p,
    )
    for m in meetings:
        mid = m["id"]
        analysis = notes.get(mid, [])
        m["transcript"] = segments.get(mid, [])
        m["notes"] = analysis[0] if analysis else None
        m["decisions"] = decisions.get(mid, [])
        m["action_items"] = tasks.get(mid, [])
        m["feedback"] = (feedback.get(mid) or [None])[0]
        m["share_links"] = shares.get(mid, [])
    return {
        "format": FORMAT,
        "exported_at": datetime.now(UTC).isoformat(),
        "account": {"id": str(user_id), "email": email, **profile},
        "waitlist": waitlist[0] if waitlist else None,
        "meetings": meetings,
        "note": "Audio recordings are not included in this file.",
    }
