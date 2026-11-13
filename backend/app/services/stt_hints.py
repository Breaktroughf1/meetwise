"""Vocabulary hints for transcription (PRD STT-05): participant names, later custom terms.

Pure function. Hints come from user input, so they are bounded and cleaned here and never
logged. Overlong or wordy entries are dropped rather than cut, so a half name is never boosted.
"""

import re
from collections.abc import Iterable

MAX_HINTS = 50  # PRD STT-05: participant names and up to 50 custom terms
MAX_HINT_CHARS = 50
MAX_HINT_WORDS = 6  # AssemblyAI word_boost entries are short phrases
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def clean_hint(value: str) -> str | None:
    """The normalised hint, or None if it is blank, too long, too wordy or has no letters."""
    text = " ".join(_CONTROL.sub(lambda m: " " if m.group() in "\t\n\r" else "", value).split())
    if not text or len(text) > MAX_HINT_CHARS or len(text.split()) > MAX_HINT_WORDS:
        return None
    if not any(ch.isalpha() for ch in text):
        return None  # numbers or punctuation alone help nobody
    return text


def build_word_hints(participants: Iterable[str], terms: Iterable[str] = ()) -> list[str]:
    hints: list[str] = []
    seen: set[str] = set()
    for raw in [*participants, *terms]:
        text = clean_hint(raw)
        if text is None or text.casefold() in seen:
            continue
        seen.add(text.casefold())
        hints.append(text)
        if len(hints) == MAX_HINTS:
            break
    return hints
