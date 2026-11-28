"""Human-judged faithfulness for an evaluation run (docs/14 §4.4, EVAL).

    cd backend
    uv run python -m evaluation.human ../eval/runs/<timestamp>

Annotators fill `human_faithful` (yes / no) in review.csv: is the extracted item, with its owner
and due date, supported by the meeting? This joins those judgements to every variant's flags
(results.json) and writes human_report.md. Prints only counts and scores.
"""

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

YES, NO = {"yes", "y", "1", "true"}, {"no", "n", "0", "false"}


@dataclass
class HumanScore:
    judged: int
    unfaithful: int
    unflagged_unfaithful: int  # wrong items shown without a "Needs review" flag
    flagged: int
    flagged_unfaithful: int

    @property
    def unfaithful_rate(self) -> float | None:
        return self.unfaithful / self.judged if self.judged else None

    @property
    def unflagged_unfaithful_rate(self) -> float | None:
        """Share of all items that are wrong and look trustworthy: the paper's main harm."""
        return self.unflagged_unfaithful / self.judged if self.judged else None

    @property
    def flag_precision(self) -> float | None:
        return self.flagged_unfaithful / self.flagged if self.flagged else None

    @property
    def flag_recall(self) -> float | None:
        return self.flagged_unfaithful / self.unfaithful if self.unfaithful else None


def judgements(review_csv: Path) -> dict[str, bool]:
    """item id -> faithful, for rows an annotator judged; other answers are skipped."""
    out = {}
    with review_csv.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            answer = (r.get("human_faithful") or "").strip().lower()
            if r.get("id") and answer in YES | NO:
                out[r["id"]] = answer in YES
    return out


def score_variants(items: list[dict], judged: dict[str, bool]) -> dict[str, HumanScore]:
    names = sorted({n for i in items for n in i["flags"]})
    scores = {}
    for name in names:
        rows = [(judged[i["id"]], i["flags"][name]) for i in items if i["id"] in judged]
        scores[name] = HumanScore(
            judged=len(rows),
            unfaithful=sum(not ok for ok, _ in rows),
            unflagged_unfaithful=sum(not ok and not flag for ok, flag in rows),
            flagged=sum(flag for _, flag in rows),
            flagged_unfaithful=sum(not ok and flag for ok, flag in rows),
        )
    return scores


def _f(v: float | None) -> str:
    return "-" if v is None else f"{v:.3f}"


def report(run_dir: Path) -> str:
    results = json.loads((run_dir / "results.json").read_text(encoding="utf-8"))
    judged = judgements(run_dir / "review.csv")
    scores = score_variants(results["items"], judged)
    total = len(results["items"])
    order = [n for n in ("baseline", "full") if n in scores] + [
        f"t{t}" for t in results.get("thresholds", []) if f"t{t}" in scores
    ]
    lines = [
        "# Human-judged faithfulness",
        "",
        f"{len(judged)} of {total} extracted items judged (`human_faithful` in review.csv).",
        "",
        "| Variant | Unfaithful | Unfaithful and unflagged | Flag precision | Flag recall |",
        "| --- | --- | --- | --- | --- |",
    ]
    for n in order:
        s = scores[n]
        lines.append(
            f"| {n} | {_f(s.unfaithful_rate)} | {_f(s.unflagged_unfaithful_rate)}"
            f" | {_f(s.flag_precision)} | {_f(s.flag_recall)} |"
        )
    text = "\n".join(lines) + "\n"
    (run_dir / "human_report.md").write_text(text, encoding="utf-8")
    return text


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("run_dir", type=Path)
    print(report(ap.parse_args(argv).run_dir))


if __name__ == "__main__":
    main()
