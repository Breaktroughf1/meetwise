"""Chat-friendly plain text export (EXP-03): WhatsApp / Slack style, *bold* via asterisks.

Pure function. AI and user text is flattened to one line per item, and the characters these apps
use for formatting (* _ ~ `) are replaced with look-alikes in content, so a quote cannot switch on
bold, italics or code formatting. Only the template's own headings are bold.
"""

from app.services.export_md import DISCLAIMER, STATUS_LABEL, UNCONFIRMED, ExportMeeting, mmss

# Deliberate look-alikes: asterisk operator, fullwidth low line, tilde operator,
# modifier apostrophe.
_FORMAT_CHARS = str.maketrans({"*": "\u2217", "_": "\uff3f", "~": "\u223c", "`": "\u02bc"})
CHAT_DISCLAIMER = DISCLAIMER.strip("_")


def _t(text: object) -> str:
    return " ".join(str(text).split()).translate(_FORMAT_CHARS)


def render_chat(m: ExportMeeting, *, include_unconfirmed: bool = True) -> str:
    decisions = [d for d in m.decisions if include_unconfirmed or d.confirmed]
    tasks = [t for t in m.tasks if include_unconfirmed or t.confirmed]
    duration = mmss(m.duration_seconds * 1000) if m.duration_seconds is not None else "—"
    people = ", ".join(_t(p) for p in m.participants) or "Not listed"

    out = [
        f"*{_t(m.title)}*",
        f"{m.meeting_date.isoformat()} · {duration} · {people}",
        "",
        "*Overview*",
        _t(m.overview),
        "",
        "*Key points*",
    ]
    for topic in m.key_points:
        out.append(f"{_t(topic.get('topic', ''))}:")
        out.extend(f"• {_t(p)}" for p in topic.get("points", []))  # type: ignore[union-attr]
    if not m.key_points:
        out.append("• None")

    out += ["", "*Decisions*"]
    for i, d in enumerate(decisions, 1):
        out.append(f"{i}. {_t(d.text)}{'' if d.confirmed else UNCONFIRMED}")
    if not decisions:
        out.append("None recorded.")

    out += ["", "*Action items*"]
    for t in tasks:
        due = t.due_date.isoformat() if t.due_date else (t.due_date_text or "Not specified")
        out.append(
            f"• {_t(t.text)}{'' if t.confirmed else UNCONFIRMED} — {_t(t.owner or 'Not specified')}"
            f", due {_t(due)}, {STATUS_LABEL.get(t.status, t.status)}"
        )
    if not tasks:
        out.append("None recorded.")

    out += ["", "*Open questions*"]
    out.extend(f"• {_t(q)}" for q in m.open_questions)
    if not m.open_questions:
        out.append("• None")

    out += ["", CHAT_DISCLAIMER, ""]
    return "\n".join(out)
