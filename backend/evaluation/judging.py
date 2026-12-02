"""Human faithfulness judging: blind sheets, merging answers back, agreement (EVAL, docs/14 §4.4).

    cd backend
    # 1. A blind sheet for the first annotator (run 1 only), without the system's flags:
    uv run python -m evaluation.judging sheet ../eval/runs/<run> --run 1 --out a1.csv
    # 2. A reproducible 20% sample of the same items for the second annotator:
    uv run python -m evaluation.judging sheet ../eval/runs/<run> --run 1 --sample 0.2 --out a2.csv
    # 3. Agreement between the two (Cohen's kappa on human_faithful):
    uv run python -m evaluation.judging kappa a1.csv a2.csv
    # 4. The first annotator's answers into the run's review.csv, for evaluation.human / tables:
    uv run python -m evaluation.judging merge ../eval/runs/<run> a1.csv

A sheet holds the item, its owner, due date and evidence quote, and an empty `human_faithful`
column (yes / no: is the item, with its owner and due date, supported by the meeting?). It leaves
out `flagged`, `auto_match`, `score` and `reference`, so annotators judge without seeing what the
system decided. Annotators read the meeting's transcript (eval/gold-*/<meeting>/transcript.txt).

Merging never overwrites a different answer already in review.csv: conflicts are counted and left
as they are. Prints counts and scores only, never meeting text.
"""

import argparse
import csv
import random
from dataclasses import dataclass
from pathlib import Path

from evaluation.human import NO, YES
from evaluation.run import REVIEW_FIELDS

SHEET_FIELDS = [
    "id",
    "meeting",
    "run",
    "kind",
    "extracted",
    "owner",
    "due_date",
    "evidence",
    "human_faithful",
    "note",
]


def _answer(text: str | None) -> bool | None:
    a = (text or "").strip().lower()
    return True if a in YES else False if a in NO else None


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def answers(path: Path) -> dict[str, bool]:
    """item id -> faithful, from a review.csv or a sheet; unanswered rows are skipped."""
    out = {}
    for r in _rows(path):
        a = _answer(r.get("human_faithful"))
        if r.get("id") and a is not None:
            out[r["id"]] = a
    return out


def make_sheet(
    run_dir: Path, out: Path, run: int | None = None, sample: float | None = None, seed: int = 7
) -> int:
    """Write a blind judging sheet; returns the number of items in it."""
    items = [r for r in _rows(run_dir / "review.csv") if r.get("id")]
    if run is not None:
        items = [r for r in items if str(r.get("run")) == str(run)]
    if sample is not None:
        k = max(1, round(len(items) * sample)) if items else 0
        chosen = set(
            random.Random(seed).sample(  # noqa: S311 - a reproducible sample, not security
                range(len(items)), k
            )
        )
        items = [r for i, r in enumerate(items) if i in chosen]  # keep meeting order
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SHEET_FIELDS)
        w.writeheader()
        for r in items:
            w.writerow(
                {k: ("" if k in ("human_faithful", "note") else r.get(k, "")) for k in SHEET_FIELDS}
            )
    return len(items)


def merge(run_dir: Path, sheet: Path) -> tuple[int, int]:
    """Copy answers from a sheet into the run's review.csv: (answers merged, conflicts kept)."""
    given = answers(sheet)
    path = run_dir / "review.csv"
    rows = _rows(path)
    merged = conflicts = 0
    for r in rows:
        new = given.get(r.get("id", ""))
        if new is None:
            continue
        old = _answer(r.get("human_faithful"))
        if old is None:
            r["human_faithful"] = "yes" if new else "no"
            merged += 1
        elif old != new:
            conflicts += 1
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return merged, conflicts


def cohen_kappa(a: list[bool], b: list[bool]) -> float | None:
    """Cohen's kappa for two raters' yes/no answers on the same items; None when chance agreement
    is 1 (both raters gave one answer to everything), where kappa is undefined."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else (po - pe) / (1 - pe)


@dataclass
class Agreement:
    n: int
    agree: int
    both_yes: int
    both_no: int
    a_yes_b_no: int
    a_no_b_yes: int
    kappa: float | None

    @property
    def observed(self) -> float | None:
        return self.agree / self.n if self.n else None


def agreement(first: Path, second: Path) -> Agreement:
    a, b = answers(first), answers(second)
    common = sorted(set(a) & set(b))
    xa, xb = [a[i] for i in common], [b[i] for i in common]
    pairs = list(zip(xa, xb, strict=True))
    return Agreement(
        n=len(common),
        agree=sum(x == y for x, y in pairs),
        both_yes=sum(x and y for x, y in pairs),
        both_no=sum(not x and not y for x, y in pairs),
        a_yes_b_no=sum(x and not y for x, y in pairs),
        a_no_b_yes=sum(not x and y for x, y in pairs),
        kappa=cohen_kappa(xa, xb),
    )


def agreement_text(r: Agreement) -> str:
    def f(v: float | None) -> str:
        return "-" if v is None else f"{v:.3f}"

    return "\n".join(
        [
            f"Items judged by both annotators: {r.n} items",
            f"Observed agreement: {f(r.observed)} ({r.agree} of {r.n})",
            f"Cohen's kappa: {f(r.kappa)}",
            f"  both faithful {r.both_yes} · both unfaithful {r.both_no}"
            f" · first yes/second no {r.a_yes_b_no} · first no/second yes {r.a_no_b_yes}",
        ]
    )


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet", help="write a blind judging sheet")
    s.add_argument("run_dir", type=Path)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--run", type=int, help="only this run (e.g. 1)")
    s.add_argument("--sample", type=float, help="share of items, e.g. 0.2 for the second annotator")
    s.add_argument("--seed", type=int, default=7)
    m = sub.add_parser("merge", help="copy a sheet's answers into the run's review.csv")
    m.add_argument("run_dir", type=Path)
    m.add_argument("sheet", type=Path)
    k = sub.add_parser("kappa", help="agreement between two annotators' sheets")
    k.add_argument("first", type=Path)
    k.add_argument("second", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "sheet":
        n = make_sheet(a.run_dir, a.out, a.run, a.sample, a.seed)
        print(f"Wrote {n} items to {a.out}")
    elif a.cmd == "merge":
        merged, conflicts = merge(a.run_dir, a.sheet)
        print(
            f"Merged {merged} answers into {a.run_dir / 'review.csv'}; {conflicts} conflicts kept"
        )
    else:
        print(agreement_text(agreement(a.first, a.second)))


if __name__ == "__main__":
    main()
