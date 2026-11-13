# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "google-genai>=1.30",   # Apache-2.0: Gemini SDK (TD §5)
#   "httpx>=0.28",          # BSD-3: AssemblyAI REST calls
#   "pydantic>=2.9",        # MIT: output schema (TD §5.1)
# ]
# ///
"""Provider smoke test (demo task D-05).

Proves the AssemblyAI and Gemini keys and the analysis prompt work before app code depends on them.

    uv run smoke.py ../fixtures/transcripts/demo-sprint-planning.txt --date 2026-11-14
    uv run smoke.py ../fixtures/audio/demo-sprint-planning.m4a --date 2026-11-14
    uv run smoke.py ../fixtures/transcripts/demo-sprint-planning.txt --dry-run   # no API calls

Keys come from spike/.env or backend/.env (both git-ignored). Output: notes JSON, latency, tokens.
This is a local developer tool: it prints notes to *your* terminal and logs nothing elsewhere.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
PROMPT_FILE = HERE.parent / "backend" / "app" / "prompts" / "analysis-v1.1.md"
AUDIO_EXT = {".mp3", ".wav", ".m4a"}
ASSEMBLYAI = "https://api.assemblyai.com/v2"


# ---- schema (copy of docs/08 §5.1; the backend owns the canonical version) ----
class Decision(BaseModel):
    decision: str = Field(max_length=400)
    evidence: str = Field(max_length=300)
    segment_idx: int | None


class ActionItem(BaseModel):
    task: str = Field(max_length=300)
    owner: str | None
    due_date: date | None
    due_date_text: str | None
    evidence: str = Field(max_length=300)
    segment_idx: int | None
    confidence: Literal["high", "medium", "low"]
    needs_review: bool


class Topic(BaseModel):
    topic: str
    points: list[str] = Field(min_length=1, max_length=5)


class MeetingAnalysis(BaseModel):
    overview: str
    key_points: list[Topic] = Field(max_length=10)
    decisions: list[Decision]
    action_items: list[ActionItem]
    open_questions: list[str]


# ---- helpers ----
Segment = tuple[int | None, str | None, str]  # (start_ms, speaker, text)
SPEAKER_LINE = re.compile(r"^([A-Za-z][A-Za-z'-]*(?: [A-Za-z][A-Za-z'-]*){0,2}):\s+(.+)$")


def load_env() -> None:
    """spike/.env first, then backend/.env (the app's keys), without overriding the shell."""
    for env in (HERE / ".env", HERE.parent / "backend" / ".env"):
        if not env.exists():
            continue
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, _, v = line.partition("=")
                value = v.split(" #")[0].strip().strip('"').strip("'")
                if value:
                    os.environ.setdefault(k.strip(), value)


def read_transcript(path: Path) -> list[Segment]:
    """One segment per spoken line; '#' lines (reader notes) are skipped (fixtures/README.md)."""
    segments: list[Segment] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = SPEAKER_LINE.match(line)
        if m:
            segments.append((None, m.group(1).strip().title(), m.group(2).strip()))
    return segments


def transcribe(path: Path) -> tuple[list[Segment], float]:
    import httpx

    key = os.environ.get("ASSEMBLYAI_API_KEY") or ""
    if not key:
        raise SystemExit("ASSEMBLYAI_API_KEY is not set (spike/.env, backend/.env or the shell).")
    headers = {"authorization": key}
    t0 = time.perf_counter()
    with httpx.Client(timeout=120, headers=headers) as client:
        upload = client.post(f"{ASSEMBLYAI}/upload", content=path.read_bytes())
        upload.raise_for_status()
        job = client.post(
            f"{ASSEMBLYAI}/transcript",
            json={"audio_url": upload.json()["upload_url"], "speaker_labels": True},
        )
        job.raise_for_status()
        job_id = job.json()["id"]
        while True:
            res = client.get(f"{ASSEMBLYAI}/transcript/{job_id}")
            res.raise_for_status()
            body = res.json()
            if body["status"] == "completed":
                break
            if body["status"] == "error":
                raise SystemExit(f"AssemblyAI error: {body.get('error')}")
            time.sleep(3)
        segments = [
            (u["start"], f"Speaker {u['speaker']}", u["text"]) for u in body.get("utterances") or []
        ]
        # Don't leave the transcript stored at the provider (docs/15 §1).
        client.delete(f"{ASSEMBLYAI}/transcript/{job_id}")
    return segments, time.perf_counter() - t0


def mmss(ms: int | None) -> str:
    if ms is None:
        return "--:--"
    s = ms // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


def _fill(template: str, values: dict[str, str]) -> str:
    """Single-pass {placeholder} substitution (inserted text is never re-scanned)."""
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m[1], m[0]), template)


def build_prompts(segments: list[Segment], title: str, meeting_date: date) -> tuple[str, str]:
    """Same layout as the backend (prompt v1.1): only rules + date in the system prompt;
    title, participants and transcript in the user message."""
    text = PROMPT_FILE.read_text(encoding="utf-8")
    system_part, _, user_part = text.partition("<!-- USER MESSAGE template -->")
    system = system_part.split("SYSTEM PROMPT starts below this line.", 1)[1]
    system = system.split("-->", 1)[1].strip()
    system = _fill(
        system,
        {"meeting_date": meeting_date.isoformat(), "meeting_weekday": meeting_date.strftime("%A")},
    )
    speakers = sorted({s for _, s, _ in segments if s})
    numbered = "\n".join(
        f"[{i}] [{mmss(start)}] {speaker or 'Unknown'}: {line}"
        for i, (start, speaker, line) in enumerate(segments)
    )
    user = _fill(
        user_part.strip(),
        {
            "title": title,
            "participants": ", ".join(speakers) or "Not listed",
            "numbered_segments": numbered,
        },
    )
    return system, user


def analyse(system: str, user: str) -> tuple[MeetingAnalysis, float, int | None, int | None]:
    from google import genai
    from google.genai import types

    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY is not set (spike/.env, backend/.env or the shell).")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    t0 = time.perf_counter()
    res = client.models.generate_content(
        model=os.environ.get("LLM_MODEL", "gemini-3.5-flash"),
        contents=user,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=MeetingAnalysis.model_json_schema(),
            temperature=0.2,
        ),
    )
    elapsed = time.perf_counter() - t0
    analysis = MeetingAnalysis.model_validate_json(res.text or "")
    usage = res.usage_metadata
    return (
        analysis,
        elapsed,
        usage.prompt_token_count if usage else None,
        usage.candidates_token_count if usage else None,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--date", type=date.fromisoformat, default=date.today())
    ap.add_argument("--title", default="Capstone sprint planning")
    ap.add_argument("--dry-run", action="store_true", help="build the prompt only; no API calls")
    args = ap.parse_args()
    load_env()

    if args.file.suffix.lower() in AUDIO_EXT:
        if args.dry_run:
            raise SystemExit("--dry-run works with transcripts only")
        segments, stt_s = transcribe(args.file)
        print(f"STT: {len(segments)} utterances in {stt_s:.1f}s", file=sys.stderr)
    else:
        segments = read_transcript(args.file)

    system, user = build_prompts(segments, args.title, args.date)
    if args.dry_run:
        print(
            f"segments={len(segments)} system_chars={len(system)} user_chars={len(user)} "
            f"schema_keys={list(MeetingAnalysis.model_json_schema()['properties'])}"
        )
        return

    if os.environ.get("GEMINI_TIER", "paid") != "paid":
        raise SystemExit("Refusing to send meeting content to a free Gemini tier (CLAUDE.md).")
    analysis, llm_s, tin, tout = analyse(system, user)
    print(json.dumps(analysis.model_dump(mode="json"), indent=2, ensure_ascii=False))
    print(f"LLM: {llm_s:.1f}s · input tokens {tin} · output tokens {tout}", file=sys.stderr)


if __name__ == "__main__":
    main()
