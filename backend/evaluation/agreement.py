"""Inter-annotator agreement on the gold set (EVAL; docs/14 §4.3 double review).

    cd backend
    uv run python -m evaluation.agreement            # every meeting with a second annotation

A second annotator writes `notes.annotator2.json` next to `notes.json`, in the same format, without
looking at the first. Agreement uses the scoring's own matcher: item F1 between the two
annotators (symmetric) for decisions and action items, and, on matched action items, how often
they agree on the owner and the due date. Prints counts and scores only.
"""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from evaluation.scoring import _as_date, date_correct, match_items, owner_correct

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "eval" / "gold"
SECOND = "notes.annotator2.json"


@dataclass
class Agreement:
    meeting: str
    decisions_a: int
    decisions_b: int
    decisions_matched: int
    actions_a: int
    actions_b: int
    actions_matched: int
    owners_agree: int
    dates_agree: int

    @staticmethod
    def _f1(a: int, b: int, m: int) -> float | None:
        return 2 * m / (a + b) if a + b else None

    @property
    def decision_f1(self) -> float | None:
        return self._f1(self.decisions_a, self.decisions_b, self.decisions_matched)

    @property
    def action_f1(self) -> float | None:
        return self._f1(self.actions_a, self.actions_b, self.actions_matched)

    @property
    def owner_agreement(self) -> float | None:
        return self.owners_agree / self.actions_matched if self.actions_matched else None

    @property
    def date_agreement(self) -> float | None:
        return self.dates_agree / self.actions_matched if self.actions_matched else None


def compare(meeting: str, a: dict, b: dict) -> Agreement:
    da, db = a.get("decisions", []), b.get("decisions", [])
    aa, ab = a.get("action_items", []), b.get("action_items", [])
    dec = match_items([x["decision"] for x in da], [x["decision"] for x in db])
    act = match_items([x["task"] for x in aa], [x["task"] for x in ab])
    owners = sum(owner_correct(aa[m.ref].get("owner"), ab[m.pred].get("owner")) for m in act)
    dates = sum(
        date_correct(
            _as_date(aa[m.ref].get("due_date")),
            aa[m.ref].get("due_date_text"),
            _as_date(ab[m.pred].get("due_date")),
            ab[m.pred].get("due_date_text"),
        )
        for m in act
    )
    return Agreement(meeting, len(da), len(db), len(dec), len(aa), len(ab), len(act), owners, dates)


def pooled(rows: list[Agreement]) -> Agreement:
    """Micro-average over all meetings (sums of counts)."""
    return Agreement(
        "all",
        *(sum(getattr(r, f) for r in rows) for f in list(Agreement.__dataclass_fields__)[1:]),
    )


def _f(v: float | None) -> str:
    return "-" if v is None else f"{v:.3f}"


def report(gold: Path) -> str:
    rows = []
    for d in sorted(p for p in gold.iterdir() if p.is_dir() and (p / SECOND).exists()):
        a = json.loads((d / "notes.json").read_text(encoding="utf-8"))
        b = json.loads((d / SECOND).read_text(encoding="utf-8"))
        rows.append(compare(d.name, a, b))
    if not rows:
        return f"No meeting has a second annotation ({SECOND}) yet."
    lines = [
        "| Meeting | Decision F1 | Action F1 | Owner agreement | Date agreement |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in [*rows, pooled(rows)]:
        lines.append(
            f"| {r.meeting} | {_f(r.decision_f1)} | {_f(r.action_f1)}"
            f" | {_f(r.owner_agreement)} | {_f(r.date_agreement)} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--gold", type=Path, default=GOLD)
    print(report(ap.parse_args(argv).gold))


if __name__ == "__main__":
    main()
