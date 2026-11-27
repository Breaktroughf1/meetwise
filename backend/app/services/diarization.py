"""Speaker labels for local transcripts (STT-03): match speech-to-text segments to diarization
turns. Pure functions; no audio, no I/O."""

from dataclasses import dataclass, replace

from app.services.providers.base import Utterance


@dataclass(frozen=True)
class SpeakerTurn:
    start_ms: int
    end_ms: int
    speaker: str  # the diarizer's raw label, e.g. "SPEAKER_00"


def speaker_names(turns: list[SpeakerTurn]) -> dict[str, str]:
    """Raw labels -> "Speaker 1", "Speaker 2"… in order of first appearance."""
    names: dict[str, str] = {}
    for turn in sorted(turns, key=lambda t: (t.start_ms, t.end_ms)):
        names.setdefault(turn.speaker, f"Speaker {len(names) + 1}")
    return names


def _overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> int:
    return max(0, min(a_end, b_end) - max(a_start, b_start))


def assign_speakers(utterances: list[Utterance], turns: list[SpeakerTurn]) -> list[Utterance]:
    """Give each utterance the speaker who talks most during it; with no overlap (a gap in the
    diarization), the speaker of the nearest turn. Utterances without timestamps, or no turns at
    all, keep their label. Never changes the text."""
    if not turns:
        return list(utterances)
    names = speaker_names(turns)
    out: list[Utterance] = []
    for u in utterances:
        if u.start_ms is None or u.end_ms is None:
            out.append(u)
            continue
        talk: dict[str, int] = {}
        for t in turns:
            ms = _overlap(u.start_ms, u.end_ms, t.start_ms, t.end_ms)
            if ms:
                talk[t.speaker] = talk.get(t.speaker, 0) + ms
        if talk:
            raw = max(talk, key=lambda s: (talk[s], -list(names).index(s)))
        else:
            mid = (u.start_ms + u.end_ms) / 2
            raw = min(turns, key=lambda t: min(abs(mid - t.start_ms), abs(mid - t.end_ms))).speaker
        out.append(replace(u, speaker=names[raw]))
    return out
