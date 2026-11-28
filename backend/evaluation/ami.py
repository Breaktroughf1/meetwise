"""Import AMI meetings into the gold-set format (EVAL; public, reproducible part of the gold set).

    cd backend
    uv run python -m evaluation.ami path/to/ami_public_manual_1.6.2.zip --out ../eval/gold-ami
    uv run python -m evaluation.run --gold ../eval/gold-ami --runs 3

The AMI Meeting Corpus and its annotations are CC BY 4.0. Cite Carletta et al. (2005),
"The AMI Meeting Corpus: A Pre-announcement", MLMI. Download the manual annotations from
https://groups.inf.ed.ac.uk/ami/download/. The imported folders are not committed: the import is
reproducible from the zip.

For each meeting with an abstractive summary:
- `transcript.txt`: the hand-corrected words of all speakers merged by time into turns, as
  `[mm:ss] Speaker: text`. In scenario meetings the speakers are named by role (Project Manager,
  Industrial Designer, User Interface Designer, Marketing Expert).
- `notes.json`: the summary's decisions, and its actions as action items. The owner is the role
  an action sentence starts with ("The project manager will …"); a group ("the team") or a
  sentence without a role has owner null. AMI summaries give no due dates, so every due date
  is null.
- `meta.json`: title, date (the recording date anchors relative dates), participants (the roles),
  source and licence, and `owners_annotated` (true for scenario meetings, whose roles give
  owners).

With `--audio-dir`, a folder holding `<meeting>.Mix-Headset.wav` files (the AMI headset mix), each
meeting's `audio` points there for WER (`evaluation.run --stt`).
"""

import argparse
import json
import re
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

ROLES = {
    "PM": "Project Manager",
    "ID": "Industrial Designer",
    "UI": "User Interface Designer",
    "ME": "Marketing Expert",
}
# How summary sentences name the roles, longest first.
_ROLE_PHRASES = [
    ("user interface designer", "User Interface Designer"),
    ("interface designer", "User Interface Designer"),
    ("ui designer", "User Interface Designer"),
    ("interface specialist", "User Interface Designer"),
    ("industrial designer", "Industrial Designer"),
    ("project manager", "Project Manager"),
    ("marketing expert", "Marketing Expert"),
    ("marketing", "Marketing Expert"),
    ("pm", "Project Manager"),
    ("ui", "User Interface Designer"),
    ("id", "Industrial Designer"),
    ("me", "Marketing Expert"),
]
# Placeholders some summaries use for "no actions" / "no decisions".
_PLACEHOLDER = re.compile(r"^\W*(?:n/?a|none|nothing)\W*$", re.I)
_ALT = "|".join(p for p, _ in _ROLE_PHRASES)
_OWNER = re.compile(r"^\s*(?:the\s+)?(?P<who>" + _ALT + r")\b", re.I)
TURN_GAP_S = 1.5
# The standard AMI scenario test split used in meeting-summarisation papers (20 meetings).
TEST_SPLIT = [
    f"{m}{s}" for m in ("ES2004", "ES2014", "IS1009", "TS3003", "TS3007") for s in "abcd"
]  # a pause this long starts a new line even for the same speaker


@dataclass
class Word:
    start: float
    speaker: str
    text: str
    punct: bool


def owner_of(action: str) -> str | None:
    """The role an action sentence starts with, or None: a group ("the team"), no role, or two
    roles sharing it ("The UI and ID will ..."), which has no single owner."""
    m = _OWNER.match(action)
    if not m:
        return None
    if re.match(r"\s*(?:and|&|,)\s*(?:the\s+)?(?:" + _ALT + r")\b", action[m.end() :], re.I):
        return None
    who = m["who"].lower()
    return next(role for phrase, role in _ROLE_PHRASES if phrase == who)


_SUBJECT = re.compile(
    r"^\s*(?:the\s+)?(?:(?:" + _ALT + r")(?:\s*(?:and|&|,)\s*(?:the\s+)?(?:" + _ALT + r"))*"
    r"|team|group|team members|members|everyone|everybody|they|all)\s+"
    r"(?:will|would|should|shall|must|is going to|are going to|is to|are to|has to|have to"
    r"|needs to|need to|is supposed to|are supposed to)\s+",
    re.I,
)


def task_of(action: str) -> str:
    """The task without its subject: "The project manager will email the slides." -> "Email the
    slides." The owner is scored separately, so role words must not decide the match."""
    m = _SUBJECT.match(action)
    if not m:
        return action
    rest = action[m.end() :].strip()
    return rest[:1].upper() + rest[1:] if rest else action


def parse_summary(xml: bytes) -> dict[str, list[str]]:
    root = ET.fromstring(xml)  # noqa: S314 - trusted corpus file
    out: dict[str, list[str]] = {"decisions": [], "actions": []}
    for section in ("decisions", "actions"):
        for el in root.iter(section):
            out[section] += [" ".join((s.text or "").split()) for s in el.iter("sentence")]
    return {k: [s for s in v if s and not _PLACEHOLDER.match(s)] for k, v in out.items()}


def parse_words(xml: bytes, speaker: str) -> list[Word]:
    root = ET.fromstring(xml)  # noqa: S314 - trusted corpus file
    words = []
    for w in root.iter("w"):
        start, text = w.get("starttime"), (w.text or "").strip()
        if start is None or not text:
            continue
        words.append(Word(float(start), speaker, text, w.get("punc") == "true"))
    return words


def turns(words: list[Word]) -> list[tuple[float, str, str]]:
    """Words of all speakers merged by time into (start, speaker, text) lines."""
    out: list[tuple[float, str, list[str]]] = []
    last_end = -1.0
    for w in sorted(words, key=lambda w: w.start):
        new = (
            not out or out[-1][1] != w.speaker or (w.start - last_end > TURN_GAP_S and not w.punct)
        )
        if new:
            out.append((w.start, w.speaker, []))
        toks = out[-1][2]
        if w.punct and toks:
            toks[-1] += w.text
        else:
            toks.append(w.text)
        last_end = w.start
    return [(s, spk, " ".join(t)) for s, spk, t in out if t]


def _stamp(seconds: float) -> str:
    s = int(seconds)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"[{h}:{m:02d}:{sec:02d}]" if h else f"[{m:02d}:{sec:02d}]"


def meetings_meta(xml: bytes) -> dict[str, dict]:
    """observation id -> {date, kind, speakers: {letter: role name}}."""
    root = ET.fromstring(xml)  # noqa: S314 - trusted corpus file
    out = {}
    for m in root.iter("meeting"):
        obs = m.get("observation")
        if not obs:
            continue
        speakers = {}
        for s in m.iter("speaker"):
            letter, role = s.get("nxt_agent"), s.get("role")
            if letter:
                speakers[letter] = ROLES.get(role or "", f"Speaker {letter}")
        out[obs] = {"date": _date(m.get("dateOnly")), "kind": m.get("type"), "speakers": speakers}
    return out


def _date(text: str | None) -> date:
    """AMI writes the recording date as dd-mm-yy (all 2004-2006)."""
    try:
        d, mth, y = (int(x) for x in (text or "").split("-"))
        return date(2000 + y, mth, d)
    except ValueError:
        return date(2005, 1, 1)


def import_meeting(z: zipfile.ZipFile, mid: str, meta: dict, out: Path, audio_dir: Path | None):
    summary = parse_summary(z.read(f"abstractive/{mid}.abssumm.xml"))
    if not summary["decisions"] and not summary["actions"]:
        return None
    speakers = meta.get("speakers", {})
    words: list[Word] = []
    for name in z.namelist():
        m = re.fullmatch(rf"words/{re.escape(mid)}\.([A-Z])\.words\.xml", name)
        if m:
            letter = m.group(1)
            words += parse_words(z.read(name), speakers.get(letter, f"Speaker {letter}"))
    if not words:
        return None
    lines = [f"{_stamp(s)} {spk}: {text}" for s, spk, text in turns(words)]
    scenario = meta.get("kind") == "scenario" and all(
        v in ROLES.values() for v in speakers.values()
    )
    d = out / mid
    d.mkdir(parents=True, exist_ok=True)
    (d / "transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    notes = {
        "decisions": [{"decision": s, "evidence": ""} for s in summary["decisions"]],
        "not_decisions": [],
        "action_items": [
            {
                "task": task_of(s),
                "owner": owner_of(s),
                "due_date": None,
                "due_date_text": None,
                "evidence": "",
            }
            for s in summary["actions"]
        ],
        "open_questions": [],
    }
    (d / "notes.json").write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")
    info = {
        "title": f"AMI meeting {mid}",
        "meeting_date": meta.get("date", date(2005, 1, 1)).isoformat(),
        "participants": sorted(set(speakers.values())),
        "source": "AMI Meeting Corpus (manual annotations 1.6.2), CC BY 4.0",
        "annotators": ["AMI abstractive summary"],
        "owners_annotated": scenario,
        "notes": "Imported by evaluation.ami; owners from the role an action sentence starts with.",
    }
    wav = audio_dir / f"{mid}.Mix-Headset.wav" if audio_dir else None
    if wav and wav.exists():
        info["audio"] = str(wav.resolve())
    (d / "meta.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    return {
        "id": mid,
        "decisions": len(notes["decisions"]),
        "actions": len(notes["action_items"]),
        "owners": sum(a["owner"] is not None for a in notes["action_items"]),
        "lines": len(lines),
    }


def run(
    zip_path: Path, out: Path, only: list[str] | None, audio_dir: Path | None, limit: int | None
):
    with zipfile.ZipFile(zip_path) as z:
        meta = meetings_meta(z.read("corpusResources/meetings.xml"))
        ids = sorted(
            n.split("/")[1].split(".")[0]
            for n in z.namelist()
            if n.startswith("abstractive/") and n.endswith(".abssumm.xml")
        )
        if only:
            ids = [i for i in ids if i in set(only)]
        done = []
        for mid in ids[:limit] if limit else ids:
            r = import_meeting(z, mid, meta.get(mid, {}), out, audio_dir)
            if r:
                done.append(r)
    return done


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("zip", type=Path, help="ami_public_manual_1.6.2.zip")
    ap.add_argument("--out", type=Path, required=True, help="gold folder to write")
    ap.add_argument("--meetings", help="comma-separated ids, e.g. ES2008a,TS3003c")
    ap.add_argument(
        "--split",
        choices=["test", "all"],
        default="all",
        help="test: the standard 20-meeting split",
    )
    ap.add_argument("--limit", type=int, help="first N meetings only")
    ap.add_argument("--audio-dir", type=Path, help="folder with <id>.Mix-Headset.wav")
    a = ap.parse_args(argv)
    only = [m.strip() for m in a.meetings.split(",")] if a.meetings else None
    if a.split == "test":
        only = TEST_SPLIT
    done = run(a.zip, a.out, only, a.audio_dir, a.limit)
    owners = sum(r["owners"] for r in done)
    actions = sum(r["actions"] for r in done)
    print(
        f"Imported {len(done)} meetings: {sum(r['decisions'] for r in done)} decisions,"
        f" {actions} action items ({owners} with a role owner) into {a.out}"
    )


if __name__ == "__main__":
    main()
