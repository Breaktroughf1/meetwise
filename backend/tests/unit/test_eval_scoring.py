"""M4 evaluation harness: scoring functions (docs/14 §4) and an offline run of the harness."""

import json
from datetime import date

from evaluation import run as eval_run
from evaluation.scoring import (
    date_correct,
    match_items,
    overlap,
    owner_correct,
    prf,
    score_meeting,
    word_error_rate,
)


def test_wer() -> None:
    assert word_error_rate("Hello, world!", "hello world") == 0.0
    assert word_error_rate("the cat sat", "the cat") == 1 / 3  # one deletion
    assert word_error_rate("the cat sat", "a cat sat down") == 2 / 3  # substitution + insertion
    assert word_error_rate("", "") == 0.0


def test_matching_is_one_to_one_and_thresholded() -> None:
    refs = ["Write the API spec for the upload endpoints", "Update the project slides"]
    preds = ["Update project slides with diagram", "Write API spec", "Book a room"]
    ms = match_items(refs, preds)
    assert [(m.ref, m.pred) for m in ms] == [(0, 1), (1, 0)]
    assert overlap("Book a room", "Write the API spec") == 0.0
    p = prf(len(refs), len(preds), ms)
    assert (p.tp, p.fp, p.fn) == (2, 1, 0)
    assert round(p.precision, 3) == 0.667 and p.recall == 1.0


def test_owner_and_date_rules() -> None:
    assert owner_correct(None, None) and owner_correct("Ravi", "Ravi Kumar")
    assert not owner_correct(None, "Ravi") and not owner_correct("Anita", "Ravi")
    d = date(2026, 11, 13)
    assert date_correct(d, "by Friday", d, "by Friday")
    assert not date_correct(d, "by Friday", None, "by Friday")
    assert date_correct(None, "next week sometime", None, "next week")  # null + words kept
    assert not date_correct(None, "next week sometime", None, None)
    assert not date_correct(None, None, d, None)  # invented date
    assert date_correct(None, None, None, None)


def test_score_meeting_counts_suggestions_as_decisions() -> None:
    reference = {
        "decisions": [{"decision": "Use Supabase for storage"}],
        "not_decisions": ["Use Firebase for the database"],
        "action_items": [{"task": "Write the API spec", "owner": "Ravi", "due_date": "2026-11-13"}],
    }
    predicted = {
        "decisions": [
            {"decision_text": "Use Supabase for storage"},
            {"decision_text": "Use Firebase for the database"},
        ],
        "action_items": [
            {
                "task_text": "Write API spec",
                "owner": "Ravi",
                "due_date": date(2026, 11, 13),
                "due_date_text": "by Friday",
            }
        ],
    }
    s = score_meeting("m", reference, predicted, evidence_ok=[True, False, True])
    assert s.decisions.precision == 0.5 and s.suggestions_as_decisions == 1
    assert s.actions.f1 == 1.0 and s.owner_accuracy == 1.0 and s.date_accuracy == 1.0
    assert round(s.unsupported_evidence, 3) == 0.333


def test_offline_run_on_the_demo_gold_meeting(tmp_path) -> None:
    out = eval_run.asyncio.run(
        eval_run.evaluate(
            eval_run.argparse.Namespace(
                gold=eval_run.GOLD, out=tmp_path, runs=1, fake=True, stt=False
            )
        )
    )
    results = json.loads((out / "results.json").read_text())
    demo = results["meetings"]["demo-sprint-planning"][0]
    # The fake LLM returns the reference-quality demo notes: the harness must score them as such.
    assert demo["action_f1"] == 1.0 and demo["decision_precision"] == 1.0
    assert demo["owner_accuracy"] == 1.0 and demo["date_accuracy"] == 1.0
    assert demo["suggestions_as_decisions"] == 0
    assert (out / "report.md").read_text().startswith("# MeetWise evaluation run")
    assert "human_confirm" in (out / "review.csv").read_text()
