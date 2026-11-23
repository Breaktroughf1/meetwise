"""Who a task is assigned to, from the viewer's side (S-08 "Assigned to me").

A task is the viewer's when it is linked to their account (TEAM-04) or when the owner name the AI
returned matches the viewer's display name. Matching only filters what the viewer sees; it never
writes an owner (CLAUDE.md rule 3).
"""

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


def assignment_for(
    owner: str | None, owner_user_id: object, viewer_id: object, keys: set[str]
) -> Assignment | None:
    if owner_user_id is not None:  # an explicit link beats a name match
        return "linked" if owner_user_id == viewer_id else None
    if owner and keys and _norm(owner) in keys:
        return "name"
    return None
