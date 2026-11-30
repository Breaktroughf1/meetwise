"""EVAL: blind judging sheets, merging judgements back, and Cohen's kappa on human_faithful."""

import csv
from pathlib import Path

import pytest

from evaluation import judging
from evaluation.run import REVIEW_FIELDS


def _review(path: Path, rows: list[dict]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in REVIEW_FIELDS})
    return path


def _row(i: int, run: int = 1, **kw) -> dict:
    return {
        "id": f"M{i}:{run}:action_items:{i}",
        "meeting": f"M{i % 3}",
        "run": run,
        "kind": "action_items",
        "reference": "secret reference",
        "extracted": f"Item {i}",
        "owner": "Project Manager",
        "evidence": "a quote",
        "score": "0.9",
        "auto_match": "yes",
        "flagged": "yes" if i % 2 else "no",
        **kw,
    }


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_kappa_values() -> None:
    assert judging.cohen_kappa([True, False, True, False], [True, False, True, False]) == 1.0
    # observed 0.5, chance 0.5 -> 0
    assert judging.cohen_kappa([True, True, False, False], [True, False, True, False]) == 0.0
    # both annotators say "yes" to everything: agreement is perfect but kappa is undefined
    assert judging.cohen_kappa([True, True], [True, True]) is None
    # textbook example: 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no -> po .70, pe .50, kappa .40
    a = [True] * 25 + [False] * 25
    b = [True] * 20 + [False] * 5 + [True] * 10 + [False] * 15
    assert judging.cohen_kappa(a, b) == pytest.approx(0.4)


def test_blind_sheet_hides_the_system_verdict(tmp_path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    rows = [_row(i) for i in range(10)] + [_row(i, run=2) for i in range(10)]
    rows.append({"meeting": "M0", "run": 1, "kind": "decisions", "auto_match": "missed"})
    _review(run_dir / "review.csv", rows)
    out = tmp_path / "sheet.csv"
    n = judging.make_sheet(run_dir, out, run=1)
    sheet = _read(out)
    assert n == 10 and len(sheet) == 10  # run 1 only, no "missed" reference rows
    assert set(sheet[0]) == set(judging.SHEET_FIELDS)
    for hidden in ("flagged", "auto_match", "score", "reference"):
        assert hidden not in sheet[0]


def test_sample_is_reproducible_and_sized(tmp_path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _review(run_dir / "review.csv", [_row(i) for i in range(50)])
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    judging.make_sheet(run_dir, a, run=1, sample=0.2, seed=7)
    judging.make_sheet(run_dir, b, run=1, sample=0.2, seed=7)
    ids_a = [r["id"] for r in _read(a)]
    assert len(ids_a) == 10 and ids_a == [r["id"] for r in _read(b)]


def test_merge_copies_answers_into_review_csv(tmp_path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _review(run_dir / "review.csv", [_row(i) for i in range(4)])
    sheet = tmp_path / "sheet.csv"
    judging.make_sheet(run_dir, sheet, run=1)
    filled = _read(sheet)
    filled[0]["human_faithful"] = "yes"
    filled[1]["human_faithful"] = " No "
    filled[2]["human_faithful"] = "maybe"  # not an answer: left empty
    with sheet.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=judging.SHEET_FIELDS)
        w.writeheader()
        w.writerows(filled)
    merged, conflicts = judging.merge(run_dir, sheet)
    assert (merged, conflicts) == (2, 0)
    review = {r["id"]: r for r in _read(run_dir / "review.csv")}
    assert review[filled[0]["id"]]["human_faithful"] == "yes"
    assert review[filled[1]["id"]]["human_faithful"] == "no"
    assert review[filled[2]["id"]]["human_faithful"] == ""
    assert review[filled[0]["id"]]["flagged"] in ("yes", "no")  # other columns kept


def test_merge_never_overwrites_a_different_answer(tmp_path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    r = _row(1, human_faithful="yes")
    _review(run_dir / "review.csv", [r])
    sheet = _review(tmp_path / "s.csv", [{**r, "human_faithful": "no"}])
    assert judging.merge(run_dir, sheet) == (0, 1)
    assert _read(run_dir / "review.csv")[0]["human_faithful"] == "yes"


def test_agreement_on_the_items_both_judged(tmp_path) -> None:
    a = _review(
        tmp_path / "a.csv", [_row(i, human_faithful="yes" if i < 3 else "no") for i in range(6)]
    )
    b_rows = [_row(i, human_faithful="yes" if i < 2 else "no") for i in range(5)]  # item 5 unjudged
    b = _review(tmp_path / "b.csv", b_rows)
    res = judging.agreement(a, b)
    assert res.n == 5 and res.agree == 4
    assert res.observed == pytest.approx(0.8)
    assert res.kappa == pytest.approx(
        judging.cohen_kappa([True, True, True, False, False], [True, True, False, False, False])
    )
    text = judging.agreement_text(res)
    assert "Cohen's kappa" in text and "5 items" in text
