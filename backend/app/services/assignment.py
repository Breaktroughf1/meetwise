"""Who a task is assigned to, from the viewer's side (S-08 "Assigned to me").

A task is the viewer's when it is linked to their account (TEAM-04) or when the owner name the AI
returned matches the viewer's display name. A first-name-only match ("Sarah" for "Sarah Chen") does
not count when another participant of that meeting has the same first name ("Sarah Lee"), so two
people who share a first name are not mixed up. Matching only filters what the viewer sees; it
never writes an owner (CLAUDE.md rule 3).
"""

from collections.abc import Iterable
from typing import Literal

Assignment = Literal["linked", "name"]


def _norm(value: str) -> str:
    return " ".join(value.split()).casefold()


def name_keys(display_name: str | None) -> set[str]:
    """Owner spellings that count as the viewer: the full display name and its first word."""
    if not display_name or not display_name.strip():
        return set()
    full = _norm(display_name)
    return {full, full.split(" ")[0]}


def _first_name_taken(first: str, full: str, participants: Iterable[str]) -> bool:
    """True when a participant other than the viewer has this first name."""
    for p in participants:
        name = _norm(p)
        if name and name != full and name.split(" ")[0] == first and name != first:
            return True
    return False


def assignment_for(
    owner: str | None,
    owner_user_id: object,
    viewer_id: object,
    keys: set[str],
    participants: Iterable[str] = (),
) -> Assignment | None:
    if owner_user_id is not None:  # an explicit link beats a name match
        return "linked" if owner_user_id == viewer_id else None
    if not owner or not keys:
        return None
    name = _norm(owner)
    if name not in keys:
        return None
    full = max(keys, key=len)
    if name != full and _first_name_taken(name, full, participants):
        return None  # first name only, and someone else in the meeting has it
    return "name"
