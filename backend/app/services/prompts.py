"""Versioned prompt files in app/prompts/ (CLAUDE.md: any change bumps the version)."""

import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
SYSTEM_MARKER = "SYSTEM PROMPT starts below this line."
USER_MARKER = "<!-- USER MESSAGE template -->"


@dataclass(frozen=True)
class PromptTemplate:
    version: str
    system: str
    user: str


@lru_cache
def load_prompt(name: str = "analysis-v1.0") -> PromptTemplate:
    raw = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    version = re.search(r"^version:\s*(\S+)", raw, re.M)
    system_part, _, user_part = raw.partition(USER_MARKER)
    system = system_part.split(SYSTEM_MARKER, 1)[1].split("-->", 1)[1].strip()
    return PromptTemplate(version[1] if version else name, system, user_part.strip())


@dataclass(frozen=True)
class PromptSegment:
    idx: int
    start_ms: int | None
    speaker: str | None
    text: str


def _mmss(ms: int | None) -> str:
    if ms is None:
        return "--:--"
    s = ms // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


def _defang(text: str) -> str:
    """Keep transcript text from closing or reopening the <transcript> delimiter (BR-19)."""
    return re.sub(r"</?\s*transcript\s*>", "[transcript]", text, flags=re.I)


def build_messages(
    template: PromptTemplate,
    *,
    title: str,
    meeting_date: date,
    participants: list[str],
    segments: list[PromptSegment],
) -> tuple[str, str]:
    """System prompt holds only rules + user-entered metadata; transcript goes in the user
    message inside <transcript> delimiters (CLAUDE.md rule 4)."""
    system = template.system.format(
        title=title,
        meeting_date=meeting_date.isoformat(),
        meeting_weekday=meeting_date.strftime("%A"),
        participants=", ".join(participants) or "Not listed",
    )
    lines = "\n".join(
        f"[{s.idx}] [{_mmss(s.start_ms)}] {_defang(s.speaker or 'Unknown')}: {_defang(s.text)}"
        for s in segments
    )
    return system, template.user.replace("{numbered_segments}", lines)
