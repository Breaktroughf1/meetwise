"""Build the paper's tables from evaluation outputs (EVAL).

    cd backend
    uv run python -m evaluation.tables \\
        --run own=../eval/runs/<own run> --run ami=../eval/runs/<ami run> \\
        --bench ../eval/bench.txt --airgap ../airgap-<time>/report.txt --out ../eval/paper

Inputs:
- each `--run` is an evaluation.run folder; human judgements are read from its review.csv when
  annotators filled `human_faithful`;
- `--bench` files hold the `BENCH {...}` lines printed by ./meetwise bench (save them with tee);
- `--airgap` is the report.txt written by ./meetwise airgap-capture.

Writes paper_tables.md and paper_tables.tex (booktabs). The tables hold numbers only, no meeting
content.
"""

import argparse
import json
import re
import statistics
from pathlib import Path

from evaluation.human import judgements, score_variants

MAIN_ROWS = [
    ("decision_precision", "Decision precision"),
    ("decision_recall", "Decision recall"),
    ("decision_f1", "Decision F1"),
    ("action_precision", "Action precision"),
    ("action_recall", "Action recall"),
    ("action_f1", "Action F1"),
    ("owner_accuracy", "Owner accuracy"),
    ("date_accuracy", "Date accuracy"),
    ("flag_precision", "Flag precision"),
    ("flag_recall", "Flag recall"),
    ("review_load", "Review load"),
    ("unflagged_precision", "Unflagged precision"),
    ("failed", "Failed runs (share)"),
]
HUMAN_ROWS = [
    ("unfaithful_rate", "Unfaithful (human)"),
    ("unflagged_unfaithful_rate", "Unfaithful and unflagged (human)"),
    ("flag_precision", "Flag precision (human)"),
    ("flag_recall", "Flag recall (human)"),
]
SWEEP_COLS = [
    ("flag_precision", "Flag P"),
    ("flag_recall", "Flag R"),
    ("review_load", "Review load"),
    ("unflagged_precision", "Unflagged P"),
]


def _pm(st: dict | None) -> str:
    return "-" if not st else f"{st['mean']:.3f} ± {st['sd']:.3f}"


def _num(v: float | None) -> str:
    return "-" if v is None else f"{v:.3f}"


def load_run(path: Path) -> dict:
    results = json.loads((path / "results.json").read_text(encoding="utf-8"))
    review = path / "review.csv"
    judged = judgements(review) if review.exists() else {}
    human = score_variants(results["items"], judged) if judged else {}
    return {"results": results, "human": human, "judged": len(judged)}


def main_table(label: str, run: dict) -> list[list[str]]:
    s = run["results"]["summary"]
    rows = [["Metric", "Baseline A", "Full system"]]
    for key, name in MAIN_ROWS:
        rows.append([name, _pm(s.get("baseline", {}).get(key)), _pm(s["full"].get(key))])
    if run["human"]:
        for key, name in HUMAN_ROWS:
            b, f = run["human"].get("baseline"), run["human"].get("full")
            rows.append(
                [name, _num(getattr(b, key) if b else None), _num(getattr(f, key) if f else None)]
            )
    return rows


def sweep_table(run: dict) -> list[list[str]]:
    res = run["results"]
    rows = [["Threshold", *(n for _, n in SWEEP_COLS)]]
    for t in res.get("thresholds", []):
        st = res["summary"].get(f"t{t}", {})
        rows.append([str(t), *(_pm(st.get(k)) for k, _ in SWEEP_COLS)])
    return rows


def parse_bench(texts: list[str]) -> list[dict]:
    out = []
    for text in texts:
        for line in text.splitlines():
            if line.startswith("BENCH "):
                out.append(json.loads(line[len("BENCH ") :]))
    return out


def _mean_sd(values: list[float], digits: int = 2) -> str:
    vals = [v for v in values if v is not None]
    if not vals:
        return "-"
    if len(vals) == 1:
        return f"{vals[0]:.{digits}f}"
    return f"{statistics.mean(vals):.{digits}f} ± {statistics.stdev(vals):.{digits}f}"


def systems_table(bench: list[dict]) -> list[list[str]]:
    """One row per recording length (runs within 5 s of each other are the same recording)."""
    groups: list[list[dict]] = []
    for b in sorted(bench, key=lambda b: b["audio_seconds"]):
        if groups and abs(groups[-1][0]["audio_seconds"] - b["audio_seconds"]) <= 5:
            groups[-1].append(b)
        else:
            groups.append([b])
    rows = [
        [
            "Audio (min)",
            "Runs",
            "Decode (s)",
            "Transcribe (s)",
            "Diarize (s)",
            "Analyse (s)",
            "RTF ASR",
            "RTF speech",
            "Peak GPU (MiB)",
            "Diarize on",
            "Analyse failed",
        ]
    ]
    for g in groups:

        def stage(name: str, g=g) -> str:
            # A failed analysis ran into the request timeout: its time is not an analysis time.
            ok = [b for b in g if not (name == "analyse" and b.get("analyse_failed"))]
            return _mean_sd([b["stages"].get(name, {}).get("seconds") for b in ok])

        rows.append(
            [
                f"{g[0]['audio_seconds'] / 60:.1f}",
                str(len(g)),
                stage("decode"),
                stage("transcribe"),
                stage("diarize"),
                stage("analyse"),
                _mean_sd([b["rtf_transcribe"] for b in g], 4),
                _mean_sd([b["rtf_speech_total"] for b in g], 4),
                _mean_sd([b["gpu_peak_mib"] for b in g], 0),
                "/".join(sorted({str(b.get("diarize_device") or "-") for b in g})),
                f"{sum(bool(b.get('analyse_failed')) for b in g)}/{len(g)}",
            ]
        )
    return rows


def parse_airgap(text: str) -> dict:
    def grab(pattern: str) -> int | None:
        m = re.search(pattern, text)
        return int(m.group(1)) if m else None

    return {
        "packets": grab(r"Packets on the MeetWise network: (\d+)"),
        "public_packets": grab(r"Packets with a public \(internet\) endpoint: (\d+)"),
        "ollama_public": grab(r"Ollama connections to public addresses: (\d+)"),
        "clean": "RESULT: no outbound traffic" in text,
    }


def markdown(rows: list[list[str]]) -> str:
    head, *body = rows
    lines = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(lines)


def _tex_escape(text: str) -> str:
    return text.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("±", r"$\pm$")


def latex(rows: list[list[str]], caption: str, label: str) -> str:
    head, *body = rows
    cols = "l" + "r" * (len(head) - 1)
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        rf"\caption{{{_tex_escape(caption)}}}",
        rf"\label{{{label}}}",
        rf"\begin{{tabular}}{{{cols}}}",
        r"\toprule",
        " & ".join(_tex_escape(h) for h in head) + r" \\",
        r"\midrule",
        *(" & ".join(_tex_escape(c) for c in r) + r" \\" for r in body),
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
    ]
    return "\n".join(lines)


def build(runs: dict[str, Path], bench_files: list[Path], airgap: Path | None, out: Path) -> str:
    out.mkdir(parents=True, exist_ok=True)
    md, tex = ["# Paper tables", ""], []
    for label, path in runs.items():
        run = load_run(path)
        res = run["results"]
        n = len(res["variants"].get("full", {}))
        cap = (
            f"Baseline A (no verification) vs full system on {label}: {n} meetings x"
            f" {res['runs_per_meeting']} runs, model {res.get('model')}, mean ± sd."
        )
        if run["judged"]:
            cap += f" Human judgements on {run['judged']} items."
        md += [f"## Main result: {label}", "", cap, "", markdown(main_table(label, run)), ""]
        tex.append(latex(main_table(label, run), cap, f"tab:main-{label}"))
        if res.get("thresholds"):
            cap2 = f"Evidence threshold sensitivity on {label} (app default 85)."
            md += [f"## Threshold sweep: {label}", "", cap2, "", markdown(sweep_table(run)), ""]
            tex.append(latex(sweep_table(run), cap2, f"tab:sweep-{label}"))
    wer_rows = [["Data", "Meetings", "WER"]]
    for label, path in runs.items():
        res = json.loads((path / "results.json").read_text(encoding="utf-8"))
        st = res["summary"].get("full", {}).get("wer")
        if st:
            wer_rows.append([label, str(len(res["variants"]["full"])), _pm(st)])
    if len(wer_rows) > 1:
        cap_w = (
            "Speech recognition: word error rate after normalisation (lowercase, no punctuation,"
            " filled pauses removed)."
        )
        md += ["## Speech recognition", "", cap_w, "", markdown(wer_rows), ""]
        tex.append(latex(wer_rows, cap_w, "tab:wer"))
    bench_all = parse_bench([p.read_text(encoding="utf-8") for p in bench_files])
    # Only runs whose speech model really ran on the GPU (the provider falls back quietly).
    bench = [b for b in bench_all if b.get("device") == "cuda"] or bench_all
    if bench:
        b0 = bench[0]
        dropped = len(bench_all) - len(bench)
        cap3 = (
            f"Systems: per-stage wall time, real-time factor and peak GPU memory (whole device)."
            f" Whisper {b0.get('whisper_model')} ({b0.get('compute_type')}), LLM {b0.get('llm')}."
        )
        if dropped:
            cap3 += f" {dropped} run(s) that fell back to the CPU are left out."
        md += ["## Systems", "", cap3, "", markdown(systems_table(bench)), ""]
        tex.append(latex(systems_table(bench), cap3, "tab:systems"))
    if airgap:
        a = parse_airgap(airgap.read_text(encoding="utf-8"))
        rows = [
            ["Measure", "Value"],
            ["Packets captured on the MeetWise network", str(a["packets"])],
            ["Packets with an internet endpoint", str(a["public_packets"])],
            ["Ollama connections to internet addresses", str(a["ollama_public"])],
            ["Result", "no outbound traffic" if a["clean"] else "outbound traffic found"],
        ]
        cap4 = "Packet capture during a full run with AIRGAPPED=true."
        md += ["## Air-gap capture", "", cap4, "", markdown(rows), ""]
        tex.append(latex(rows, cap4, "tab:airgap"))
    text = "\n".join(md)
    (out / "paper_tables.md").write_text(text + "\n", encoding="utf-8")
    (out / "paper_tables.tex").write_text("\n\n".join(tex) + "\n", encoding="utf-8")
    return text


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", action="append", default=[], help="label=path/to/run (repeatable)")
    ap.add_argument("--bench", action="append", type=Path, default=[])
    ap.add_argument("--airgap", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    runs = dict(r.split("=", 1) for r in a.run)
    print(build({k: Path(v) for k, v in runs.items()}, a.bench, a.airgap, a.out))


if __name__ == "__main__":
    main()
