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
from app.schemas.analysis import MeetingAnalysis
from app.services import providers
from app.services.analysis_pipeline import (
    AnalysisInvalid,
    AnalysisOutcome,
    check_analysis,
    run_analysis,
)
from app.services.evidence import verify_evidence
from app.services.prompts import PromptSegment
from app.services.providers.base import ProviderError
from app.services.providers.embeddings import FakeEmbeddingProvider
from app.services.providers.fake import FakeLLMProvider
from app.services.providers.gemini import estimate_cost
from app.services.transcript_text import parse_transcript_text
from evaluation.scoring import (
    MATCH_THRESHOLD,
    SIM_THRESHOLD,
    MeetingScore,
    score_meeting,
    spoken_text,
    word_error_rate,
)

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


DEFAULT_THRESHOLDS = (60, 65, 70, 75, 80, 85, 90, 95)
REPORT_METRICS = (
    "decision_precision",
    "decision_recall",
    "decision_f1",
    "action_precision",
    "action_recall",
    "action_f1",
    "owner_accuracy",
    "date_accuracy",
    "flag_precision",
    "flag_recall",
    "review_load",
    "unflagged_precision",
    "suggestions_as_decisions",
)


def checked_prediction(decisions, items) -> tuple[dict, list[bool]]:
    """Notes after the code checks (the full system), and its needs_review flags."""
    pred = {
        "decisions": [
            {"decision_text": d.decision_text, "evidence": d.evidence} for d in decisions
        ],
        "action_items": [
            {
                "task_text": a.task_text,
                "owner": a.owner,
                "due_date": a.due_date,
                "due_date_text": a.due_date_text,
                "evidence": a.evidence,
            }
            for a in items
        ],
    }
    return pred, [d.needs_review for d in decisions] + [a.needs_review for a in items]


def baseline_prediction(raw: MeetingAnalysis) -> tuple[dict, list[bool]]:
    """Baseline A (no verification): the model's output exactly as returned. Its owners and
    dates are kept as given and nothing is flagged."""
    pred = {
        "decisions": [
            {"decision_text": d.decision.strip(), "evidence": d.evidence} for d in raw.decisions
        ],
        "action_items": [
            {
                "task_text": a.task.strip(),
                "owner": (a.owner or "").strip() or None,
                "due_date": a.due_date,
                "due_date_text": (a.due_date_text or "").strip() or None,
                "evidence": a.evidence,
            }
            for a in raw.action_items
        ],
    }
    n = len(raw.decisions) + len(raw.action_items)
    return pred, [False] * n


def evidence_ok(pred: dict, segment_idx: list[int | None], texts: list[str]) -> list[bool]:
    """The automatic evidence check at the app's threshold, as a measurement of the output."""
    items = [*pred["decisions"], *pred["action_items"]]
    return [
        verify_evidence(i["evidence"], texts, idx).verified
        for i, idx in zip(items, segment_idx, strict=True)
    ]


async def transcribe(audio: Path) -> str:
    stt = providers.get_stt_provider(get_settings())
    job = await stt.submit(await asyncio.to_thread(audio.read_bytes))
    while (result := await stt.poll(job)) is None:  # noqa: ASYNC110 - polling a provider
        await asyncio.sleep(3)
    return "\n".join(f"{u.speaker or 'Speaker'}: {u.text}" for u in result.utterances)


def release_speech_models() -> None:
    """Free the GPU memory the speech models hold, so the LLM gets the whole GPU next. On an 8 GB
    card Whisper, the speaker model and a 7B LLM do not fit together."""
    import gc
    import sys

    from app.services.providers import faster_whisper as fw
    from app.services.providers import pyannote_diarizer as pd

    fw._MODELS.clear()
    pd._PIPELINES.clear()
    pd._DEVICES.clear()
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()


async def transcribe_all(gold: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    """Speech first, for every meeting with audio: (transcripts, failures by meeting id). A failed
    transcription skips that meeting instead of stopping the run."""
    done, failed = {}, {}
    for g in gold:
        audio = g["meta"].get("audio")
        if not audio:
            continue
        try:
            done[g["id"]] = await transcribe(g["dir"] / audio)
            print(f"{g['id']}: transcribed")
        except ProviderError as exc:
            failed[g["id"]] = str(exc)[:200]
            print(f"{g['id']}: transcription FAILED ({failed[g['id']]}); meeting skipped")
    release_speech_models()
    return done, failed


async def similarity_for(embedder, texts: list[str]):
    """Cosine similarity between texts, from one embedding call (docs/14 §4.4 matching)."""
    unique = sorted({t for t in texts if t})
    if embedder is None or not unique:
        return None
    vectors = dict(zip(unique, await embedder.embed(unique, task="document"), strict=True))

    def cosine(a: str, b: str) -> float:
        va, vb = vectors.get(a), vectors.get(b)
        if not va or not vb:
            return 0.0
        dot = sum(x * y for x, y in zip(va, vb, strict=True))
        na = sum(x * x for x in va) ** 0.5
        nb = sum(y * y for y in vb) ** 0.5
        return dot / (na * nb) if na and nb else 0.0

    return cosine


def _item_texts(notes: dict, preds: dict) -> list[str]:
    texts = [d["decision"] for d in notes.get("decisions", [])]
    texts += [a["task"] for a in notes.get("action_items", [])]
    for pred, _ in preds.values():
        texts += [d["decision_text"] for d in pred["decisions"]]
        texts += [a["task_text"] for a in pred["action_items"]]
    return texts


async def evaluate(args: argparse.Namespace) -> Path:
    llm = FakeLLMProvider() if args.fake else providers.get_llm_provider(get_settings())
    embedder = None
    if not getattr(args, "lexical", False):
        embedder = (
            FakeEmbeddingProvider()
            if args.fake
            else providers.get_embedding_provider(get_settings())
        )
    out = args.out / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    review: list[dict] = []
    items: list[dict] = []
    variants: dict[str, dict[str, list[dict]]] = {}
    gold = load_gold(args.gold)
    hypotheses, stt_failed = await transcribe_all(gold) if args.stt else ({}, {})
    for g in gold:
        text, wer = g["transcript"], None
        audio = g["meta"].get("audio")
        if args.stt and audio:
            if g["id"] not in hypotheses:
                continue  # transcription failed: never fall back to the reference transcript
            hypothesis = hypotheses[g["id"]]
            wer = word_error_rate(spoken_text(g["transcript"]), spoken_text(hypothesis))
            text = hypothesis
        segs = [
            PromptSegment(s.idx, s.start_ms, s.speaker, s.text) for s in parse_transcript_text(text)
        ]
        texts = [x.text for x in segs]
        meeting_date = date.fromisoformat(g["meta"]["meeting_date"])
        participants = g["meta"].get("participants", [])
        owners_annotated = g["meta"].get("owners_annotated", True)
        names = ["full"] + ([] if args.no_baseline else ["baseline"])
        names += [f"t{t}" for t in args.thresholds]
        for run in range(1, args.runs + 1):
            started = time.monotonic()
            failure = None
            try:
                outcome = await run_analysis(
                    llm,
                    title=g["meta"]["title"],
                    meeting_date=meeting_date,
                    participants=participants,
                    segments=segs,
                )
            except (AnalysisInvalid, ProviderError, TimeoutError) as exc:
                # The product shows the user an error (E-AI-01/02): score it as no notes.
                outcome, failure = None, f"{type(exc).__name__}: {exc}"[:200]
            seconds = time.monotonic() - started
            preds: dict[str, tuple[dict, list[bool]]]
            if outcome is None or outcome.raw is None:
                empty = {"decisions": [], "action_items": []}
                preds = {name: (empty, []) for name in names}
                seg_idx: list[int | None] = []
            else:
                raw = outcome.raw
                seg_idx = [d.segment_idx for d in raw.decisions] + [
                    a.segment_idx for a in raw.action_items
                ]
                # One model call, scored several ways (a paired comparison on identical output).
                preds = {"full": checked_prediction(outcome.decisions, outcome.action_items)}
                if not args.no_baseline:
                    preds["baseline"] = baseline_prediction(raw)
                for t in args.thresholds:
                    decs, acts = check_analysis(
                        raw,
                        segments=segs,
                        participants=participants,
                        meeting_date=meeting_date,
                        evidence_threshold=t,
                    )
                    preds[f"t{t}"] = checked_prediction(decs, acts)
            ev = evidence_ok(preds["full"][0], seg_idx, texts)
            cost = (
                estimate_cost(outcome.model, outcome.input_tokens, outcome.output_tokens)
                if outcome
                else None
            )
            similarity = await similarity_for(embedder, _item_texts(g["notes"], preds))
            scores: dict[str, MeetingScore] = {}
            for name, (pred, flags) in preds.items():
                s = score_meeting(
                    g["id"],
                    g["notes"],
                    pred,
                    evidence_ok=ev,
                    wer=wer,
                    flags=flags,
                    owners_annotated=owners_annotated,
                    similarity=similarity,
                    sim_threshold=getattr(args, "sim_threshold", SIM_THRESHOLD),
                )
                scores[name] = s
                variants.setdefault(name, {}).setdefault(g["id"], []).append(
                    row(s, seconds, outcome, cost)
                )
            full_pred, full_flags = preds["full"]
            review.extend(review_rows(g, run, full_pred, scores["full"], full_flags))
            items.extend(item_rows(g["id"], run, preds, scores["full"]))
            full = scores["full"]
            if failure:
                print(f"{g['id']} run {run}: FAILED ({failure}); scored as no notes")
                continue
            print(
                f"{g['id']} run {run}: action F1 {full.actions.f1:.2f},"
                f" decision P {full.decisions.precision:.2f},"
                f" flag P/R {_fmt(full.flags.precision)}/{_fmt(full.flags.recall)}"
            )
    write_outputs(out, variants, review, items, llm, args, stt_failed)
    return out


def _fmt(v: float | None) -> str:
    return "-" if v is None else f"{v:.2f}"


def item_id(meeting: str, run: int, kind: str, j: int) -> str:
    return f"{meeting}/{run}/{kind}/{j}"


def item_rows(meeting: str, run: int, preds: dict, full: MeetingScore) -> list[dict]:
    """Every extracted item with its flag in each variant, so human judgements in review.csv
    can be joined back (evaluation.human)."""
    pred, _ = preds["full"]
    keys = [("decisions", j) for j in range(len(pred["decisions"]))] + [
        ("action_items", j) for j in range(len(pred["action_items"]))
    ]
    return [
        {
            "id": item_id(meeting, run, kind, j),
            "auto_wrong": full.wrong[k],
            "flags": {name: flags[k] for name, (_, flags) in preds.items()},
        }
        for k, (kind, j) in enumerate(keys)
    ]


def row(s: MeetingScore, seconds: float, outcome: AnalysisOutcome | None, cost) -> dict:
    f = s.flags
    return {
        "failed": 0 if outcome else 1,
        "action_precision": s.actions.precision,
        "action_recall": s.actions.recall,
        "action_f1": s.actions.f1,
        "decision_precision": s.decisions.precision,
        "decision_recall": s.decisions.recall,
        "decision_f1": s.decisions.f1,
        "owner_accuracy": s.owner_accuracy,
        "date_accuracy": s.date_accuracy,
        "flag_precision": f.precision if f else None,
        "flag_recall": f.recall if f else None,
        "review_load": f.review_load if f else None,
        "unflagged_precision": f.unflagged_precision if f else None,
        "suggestions_as_decisions": s.suggestions_as_decisions,
        "unsupported_evidence": s.unsupported_evidence,
        "wer": s.wer,
        "seconds": round(seconds, 2),
        "llm_calls": outcome.llm_calls if outcome else None,
        "input_tokens": outcome.input_tokens if outcome else None,
        "output_tokens": outcome.output_tokens if outcome else None,
        "cost_usd": float(cost) if cost is not None else None,
        "prompt_version": outcome.prompt_version if outcome else None,
        "model": outcome.model if outcome else None,
    }


REVIEW_FIELDS = [
    "id",
    "meeting",
    "run",
    "kind",
    "reference",
    "extracted",
    "owner",
    "due_date",
    "evidence",
    "score",
    "auto_match",
    "flagged",
    "human_confirm",
    "human_faithful",
]


def review_rows(g: dict, run: int, pred: dict, s: MeetingScore, flags: list[bool]) -> list[dict]:
    """The sheet annotators fill in: human_confirm (is the match right, docs/14 §4.4) and
    human_faithful (is the item supported by the meeting: yes / no)."""
    rows = []
    offset = 0
    for kind, ref_key, pred_key in (
        ("decisions", "decision", "decision_text"),
        ("action_items", "task", "task_text"),
    ):
        refs, preds = g["notes"].get(kind, []), pred[kind]
        matched = {m.pred: m for m in s.matches[kind]}
        matched_refs = {m.ref for m in s.matches[kind]}
        for j, p in enumerate(preds):
            m = matched.get(j)
            rows.append(
                {
                    "id": item_id(g["id"], run, kind, j),
                    "meeting": g["id"],
                    "run": run,
                    "kind": kind,
                    "reference": refs[m.ref][ref_key] if m else "",
                    "extracted": p[pred_key],
                    "owner": p.get("owner") or "",
                    "due_date": p.get("due_date") or "",
                    "evidence": p.get("evidence", ""),
                    "score": round(m.score, 2) if m else "",
                    "auto_match": "yes" if m else "no",
                    "flagged": "yes" if flags[offset + j] else "no",
                    "human_confirm": "",
                    "human_faithful": "",
                }
            )
        offset += len(preds)
        for i, r in enumerate(refs):
            if i not in matched_refs:
                rows.append(
                    {
                        "id": "",
                        "meeting": g["id"],
                        "run": run,
                        "kind": kind,
                        "reference": r[ref_key],
                        "extracted": "",
                        "owner": "",
                        "due_date": "",
                        "evidence": "",
                        "score": "",
                        "auto_match": "missed",
                        "flagged": "",
                        "human_confirm": "",
                        "human_faithful": "",
                    }
                )
    return rows


def _stats(values: list) -> dict | None:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return {
        "mean": round(statistics.mean(vals), 3),
        "sd": round(statistics.stdev(vals), 3) if len(vals) > 1 else 0.0,
        "min": round(min(vals), 3),
        "max": round(max(vals), 3),
        "n": len(vals),
    }


TARGETS = {  # docs/14 §4.1 (R1)
    "action_f1": ("≥ 0.80", lambda v: v >= 0.80),
    "owner_accuracy": ("≥ 0.90", lambda v: v >= 0.90),
    "date_accuracy": ("≥ 0.90", lambda v: v >= 0.90),
    "decision_precision": ("≥ 0.85", lambda v: v >= 0.85),
    "unsupported_evidence": ("≤ 0.05", lambda v: v <= 0.05),
    "wer": ("≤ 0.15 clean / 0.25 noisy", lambda v: v <= 0.25),
}


def summarise(per_meeting: dict[str, list[dict]]) -> dict:
    metrics = list(next(iter(per_meeting.values()))[0]) if per_meeting else []
    numeric = [m for m in metrics if m not in ("prompt_version", "model")]
    return {m: _stats([r[m] for runs in per_meeting.values() for r in runs]) for m in numeric}


def _cell(st: dict | None) -> str:
    return "-" if not st else f"{st['mean']:.3f} ± {st['sd']:.3f}"


def write_outputs(
    out: Path, variants: dict, review: list, items: list, llm, args, stt_failed=None
) -> None:
    summaries = {name: summarise(per) for name, per in variants.items()}
    results = {
        "created_at": datetime.now(UTC).isoformat(),
        "provider": llm.name,
        "model": getattr(llm, "model", None),
        "runs_per_meeting": args.runs,
        "thresholds": list(args.thresholds),
        "matching": {
            "dice": MATCH_THRESHOLD,
            "cosine": None
            if getattr(args, "lexical", False)
            else getattr(args, "sim_threshold", SIM_THRESHOLD),
        },
        "variants": variants,
        "summary": summaries,
        "items": items,
        "stt_failed": stt_failed or {},
    }
    (out / "results.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    with (out / "review.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_FIELDS)
        w.writeheader()
        w.writerows(review)
    n_meetings = len(variants.get("full", {}))
    lines = [
        "# MeetWise evaluation run",
        "",
        f"Provider `{llm.name}`, model `{getattr(llm, 'model', '?')}`,"
        f" {n_meetings} meetings x {args.runs} runs. Values: mean ± sd over meetings and runs.",
        "Automatic matching (pre-review). Confirm matches and judge faithfulness in review.csv,"
        " then run `python -m evaluation.human` on this folder (docs/14 §4.4).",
        "",
    ]
    if "baseline" in summaries:
        lines += [
            "## Baseline A (no verification) vs full system",
            "",
            "Both columns score the same model output: the baseline as returned, the full system"
            " after the evidence, owner and date checks.",
            "",
            "| Metric | Baseline A | Full system |",
            "| --- | --- | --- |",
        ]
        for m in REPORT_METRICS:
            lines.append(
                f"| {m} | {_cell(summaries['baseline'].get(m))}"
                f" | {_cell(summaries['full'].get(m))} |"
            )
        lines.append("")
    if args.thresholds:
        lines += [
            "## Evidence threshold sensitivity",
            "",
            "| Threshold | Flag precision | Flag recall | Review load | Unflagged precision |",
            "| --- | --- | --- | --- | --- |",
        ]
        for t in args.thresholds:
            st = summaries[f"t{t}"]
            lines.append(
                f"| {t} | {_cell(st.get('flag_precision'))} | {_cell(st.get('flag_recall'))}"
                f" | {_cell(st.get('review_load'))} | {_cell(st.get('unflagged_precision'))} |"
            )
        lines.append("")
    lines += [
        "## Targets (full system)",
        "",
        "| Metric | Mean | Target | Met |",
        "| --- | --- | --- | --- |",
    ]
    for m, (target, ok) in TARGETS.items():
        st = summaries["full"].get(m)
        if st:
            lines.append(f"| {m} | {st['mean']} | {target} | {'yes' if ok(st['mean']) else 'no'} |")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Results in {out}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--gold", type=Path, default=GOLD)
    ap.add_argument("--out", type=Path, default=RUNS)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--fake", action="store_true", help="fake LLM (offline harness check)")
    ap.add_argument("--stt", action="store_true", help="transcribe gold audio and score WER")
    ap.add_argument(
        "--thresholds",
        type=lambda v: tuple(int(x) for x in v.split(",") if x.strip()),
        default=DEFAULT_THRESHOLDS,
        help="evidence thresholds to re-check the same output at (default 60..95; '' for none)",
    )
    ap.add_argument("--no-baseline", action="store_true", help="skip Baseline A (no verification)")
    ap.add_argument(
        "--lexical", action="store_true", help="match by word overlap only (no embeddings)"
    )
    ap.add_argument(
        "--sim-threshold",
        type=float,
        default=SIM_THRESHOLD,
        help="embedding cosine for a candidate match (default 0.80, docs/14 §4.4)",
    )
    asyncio.run(evaluate(ap.parse_args(argv)))


if __name__ == "__main__":
    main()
