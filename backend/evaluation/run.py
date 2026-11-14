"""Run the AI evaluation over the gold set (docs/14 §4).

    cd backend
    uv run python -m evaluation.run                 # providers from backend/.env, 3 runs each
    uv run python -m evaluation.run --fake --runs 1 # offline check of the harness itself
    uv run python -m evaluation.run --stt           # also transcribe gold audio and score WER

Writes eval/runs/<UTC timestamp>/: results.json, report.md (DL-07 tables) and review.csv (every
candidate match, for the human confirmation docs/14 §4.4 asks for). Prints only scores and
counts, never transcript text. Real providers cost money: check backend/.env first.
"""

import argparse
import asyncio
import csv
import json
import statistics
import time
from datetime import UTC, date, datetime
from pathlib import Path

from app.core.config import get_settings
from app.services import providers
from app.services.analysis_pipeline import AnalysisOutcome, run_analysis
from app.services.evidence import verify_evidence
from app.services.prompts import PromptSegment
from app.services.providers.fake import FakeLLMProvider
from app.services.providers.gemini import estimate_cost
from app.services.transcript_text import parse_transcript_text
from evaluation.scoring import MeetingScore, score_meeting, word_error_rate

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "eval" / "gold"
RUNS = ROOT / "eval" / "runs"


def load_gold(gold_dir: Path) -> list[dict]:
    meetings = []
    for d in sorted(p for p in gold_dir.iterdir() if p.is_dir()):
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        meetings.append(
            {
                "id": d.name,
                "dir": d,
                "meta": meta,
                "transcript": (d / "transcript.txt").read_text(encoding="utf-8"),
                "notes": json.loads((d / "notes.json").read_text(encoding="utf-8")),
            }
        )
    return meetings


def predicted(outcome: AnalysisOutcome) -> dict:
    return {
        "decisions": [{"decision_text": d.decision_text} for d in outcome.decisions],
        "action_items": [
            {
                "task_text": a.task_text,
                "owner": a.owner,
                "due_date": a.due_date,
                "due_date_text": a.due_date_text,
            }
            for a in outcome.action_items
        ],
    }


def evidence_flags(outcome: AnalysisOutcome, texts: list[str]) -> list[bool]:
    items = [*outcome.decisions, *outcome.action_items]
    return [verify_evidence(i.evidence, texts, i.segment_idx).verified for i in items]


async def transcribe(audio: Path) -> str:
    stt = providers.get_stt_provider(get_settings())
    job = await stt.submit(await asyncio.to_thread(audio.read_bytes))
    while (result := await stt.poll(job)) is None:  # noqa: ASYNC110 - polling a provider
        await asyncio.sleep(3)
    return "\n".join(f"{u.speaker or 'Speaker'}: {u.text}" for u in result.utterances)


async def evaluate(args: argparse.Namespace) -> Path:
    llm = FakeLLMProvider() if args.fake else providers.get_llm_provider(get_settings())
    out = args.out / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    review = []
    per_meeting: dict[str, list[dict]] = {}
    for g in load_gold(args.gold):
        text, wer = g["transcript"], None
        audio = g["meta"].get("audio")
        if args.stt and audio:
            hypothesis = await transcribe(g["dir"] / audio)
            wer = word_error_rate(g["transcript"], hypothesis)
            text = hypothesis
        segs = [
            PromptSegment(s.idx, s.start_ms, s.speaker, s.text) for s in parse_transcript_text(text)
        ]
        for run in range(1, args.runs + 1):
            started = time.monotonic()
            outcome = await run_analysis(
                llm,
                title=g["meta"]["title"],
                meeting_date=date.fromisoformat(g["meta"]["meeting_date"]),
                participants=g["meta"].get("participants", []),
                segments=segs,
            )
            seconds = time.monotonic() - started
            pred = predicted(outcome)
            s = score_meeting(
                g["id"],
                g["notes"],
                pred,
                evidence_ok=evidence_flags(outcome, [x.text for x in segs]),
                wer=wer,
            )
            cost = estimate_cost(outcome.model, outcome.input_tokens, outcome.output_tokens)
            per_meeting.setdefault(g["id"], []).append(row(s, seconds, outcome, cost))
            review.extend(review_rows(g, run, pred, s))
            print(
                f"{g['id']} run {run}: action F1 {s.actions.f1:.2f},"
                f" decision P {s.decisions.precision:.2f}"
            )
    write_outputs(out, per_meeting, review, llm, args)
    return out


def row(s: MeetingScore, seconds: float, outcome: AnalysisOutcome, cost) -> dict:
    return {
        "action_precision": s.actions.precision,
        "action_recall": s.actions.recall,
        "action_f1": s.actions.f1,
        "decision_precision": s.decisions.precision,
        "decision_recall": s.decisions.recall,
        "owner_accuracy": s.owner_accuracy,
        "date_accuracy": s.date_accuracy,
        "suggestions_as_decisions": s.suggestions_as_decisions,
        "unsupported_evidence": s.unsupported_evidence,
        "wer": s.wer,
        "seconds": round(seconds, 2),
        "llm_calls": outcome.llm_calls,
        "input_tokens": outcome.input_tokens,
        "output_tokens": outcome.output_tokens,
        "cost_usd": float(cost) if cost is not None else None,
        "prompt_version": outcome.prompt_version,
        "model": outcome.model,
    }


def review_rows(g: dict, run: int, pred: dict, s: MeetingScore) -> list[dict]:
    rows = []
    for kind, ref_key, pred_key in (
        ("action_items", "task", "task_text"),
        ("decisions", "decision", "decision_text"),
    ):
        refs, preds = g["notes"].get(kind, []), pred[kind]
        matched = {m.pred: m for m in s.matches[kind]}
        matched_refs = {m.ref for m in s.matches[kind]}
        for j, p in enumerate(preds):
            m = matched.get(j)
            rows.append(
                {
                    "meeting": g["id"],
                    "run": run,
                    "kind": kind,
                    "reference": refs[m.ref][ref_key] if m else "",
                    "extracted": p[pred_key],
                    "score": round(m.score, 2) if m else "",
                    "auto_match": "yes" if m else "no",
                    "human_confirm": "",
                }
            )
        for i, r in enumerate(refs):
            if i not in matched_refs:
                rows.append(
                    {
                        "meeting": g["id"],
                        "run": run,
                        "kind": kind,
                        "reference": r[ref_key],
                        "extracted": "",
                        "score": "",
                        "auto_match": "missed",
                        "human_confirm": "",
                    }
                )
    return rows


def _stats(values: list) -> dict | None:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return {
        "mean": round(statistics.mean(vals), 3),
        "min": round(min(vals), 3),
        "max": round(max(vals), 3),
    }


TARGETS = {  # docs/14 §4.1 (R1)
    "action_f1": ("≥ 0.80", lambda v: v >= 0.80),
    "owner_accuracy": ("≥ 0.90", lambda v: v >= 0.90),
    "date_accuracy": ("≥ 0.90", lambda v: v >= 0.90),
    "decision_precision": ("≥ 0.85", lambda v: v >= 0.85),
    "unsupported_evidence": ("≤ 0.05", lambda v: v <= 0.05),
    "wer": ("≤ 0.15 clean / 0.25 noisy", lambda v: v <= 0.25),
}


def write_outputs(out: Path, per_meeting: dict, review: list, llm, args) -> None:
    metrics = list(next(iter(per_meeting.values()))[0]) if per_meeting else []
    numeric = [m for m in metrics if m not in ("prompt_version", "model")]
    summary = {m: _stats([r[m] for runs in per_meeting.values() for r in runs]) for m in numeric}
    results = {
        "created_at": datetime.now(UTC).isoformat(),
        "provider": llm.name,
        "model": getattr(llm, "model", None),
        "runs_per_meeting": args.runs,
        "meetings": per_meeting,
        "summary": summary,
    }
    (out / "results.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    with (out / "review.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "meeting",
                "run",
                "kind",
                "reference",
                "extracted",
                "score",
                "auto_match",
                "human_confirm",
            ],
        )
        w.writeheader()
        w.writerows(review)
    lines = [
        "# MeetWise evaluation run",
        "",
        f"Provider `{llm.name}`, model `{getattr(llm, 'model', '?')}`,"
        f" {len(per_meeting)} meetings x {args.runs} runs.",
        "Automatic matching (pre-review). Confirm matches in review.csv (docs/14 §4.4).",
        "",
        "| Metric | Mean | Min-max | Target | Met |",
        "| --- | --- | --- | --- | --- |",
    ]
    for m in numeric:
        st = summary.get(m)
        if not st:
            continue
        target, ok = TARGETS.get(m, ("", None))
        met = ("yes" if ok(st["mean"]) else "no") if ok else ""
        lines.append(f"| {m} | {st['mean']} | {st['min']}-{st['max']} | {target} | {met} |")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Results in {out}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--gold", type=Path, default=GOLD)
    ap.add_argument("--out", type=Path, default=RUNS)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--fake", action="store_true", help="fake LLM (offline harness check)")
    ap.add_argument("--stt", action="store_true", help="transcribe gold audio and score WER")
    asyncio.run(evaluate(ap.parse_args(argv)))


if __name__ == "__main__":
    main()
