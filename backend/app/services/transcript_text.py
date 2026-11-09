"""Plain-text transcript → segments (docs/08 §2): one segment per non-empty line, an optional
leading timestamp ([mm:ss], hh:mm:ss) and an optional `Name:` speaker prefix (1 to 3 words)."""

import re
from dataclasses import dataclass

_TS = re.compile(r"^\[?(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\]?\s+")
_SPEAKER = re.compile(r"^([A-Za-z][A-Za-z'-]*(?: [A-Za-z][A-Za-z'-]*){0,2}):\s+(.+)$")


@dataclass(frozen=True)
class Segment:
    idx: int
    start_ms: int | None
    end_ms: int | None
    speaker: str | None
    text: str


def _speaker_name(raw: str) -> str:
    return raw.title() if raw.isupper() else raw


def parse_transcript_text(text: str) -> list[Segment]:
    segments: list[Segment] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):  # '#' lines are reader notes (fixtures/README.md)
            continue
        start_ms: int | None = None
        ts = _TS.match(line)
        if ts:
            h, m, s = (int(g) if g else 0 for g in ts.groups())
            start_ms = ((h * 60 + m) * 60 + s) * 1000
            line = line[ts.end() :]
        speaker: str | None = None
        sp = _SPEAKER.match(line)
        if sp:
            speaker, line = _speaker_name(sp.group(1)), sp.group(2).strip()
        segments.append(Segment(len(segments), start_ms, None, speaker, line))
    return segments
