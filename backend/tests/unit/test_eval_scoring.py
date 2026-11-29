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
    # Filled pauses are not words the recogniser is scored on.
    assert word_error_rate("Um, the cat uh sat. Mm-hmm.", "the cat sat") == 0.0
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


def _run(tmp_path, **kw):
    ns = {
        "gold": eval_run.GOLD,
        "out": tmp_path,
        "runs": 1,
        "fake": True,
        "stt": False,
        "thresholds": (60, 85, 95),
        "no_baseline": False,
    } | kw
    return eval_run.asyncio.run(eval_run.evaluate(eval_run.argparse.Namespace(**ns)))


def test_offline_run_on_the_gold_meeting(tmp_path) -> None:
    out = _run(tmp_path)
    results = json.loads((out / "results.json").read_text())
    sample = results["variants"]["full"]["sprint-planning"][0]
    # The fake LLM returns the reference-quality notes: the harness must score them as such.
    assert sample["action_f1"] == 1.0 and sample["decision_precision"] == 1.0
    assert sample["owner_accuracy"] == 1.0 and sample["date_accuracy"] == 1.0
    assert sample["suggestions_as_decisions"] == 0
    report = (out / "report.md").read_text()
    assert report.startswith("# MeetWise evaluation run")
    assert "Baseline A (no verification) vs full system" in report
    assert "| 60 |" in report and "| 95 |" in report
    review = (out / "review.csv").read_text()
    assert "human_confirm" in review and "human_faithful" in review


def test_baseline_and_full_score_the_same_model_output(tmp_path) -> None:
    """EVAL: the paired comparison. Same items, so F1 is equal; the baseline keeps the model's
    computed date (wrong for "by Friday" here) and flags nothing."""
    results = json.loads((_run(tmp_path) / "results.json").read_text())
    base = results["variants"]["baseline"]["sprint-planning"][0]
    full = results["variants"]["full"]["sprint-planning"][0]
    assert base["action_f1"] == full["action_f1"]
    assert base["review_load"] == 0.0 and base["flag_precision"] is None
    assert full["review_load"] > 0
    assert full["date_accuracy"] >= base["date_accuracy"]
    assert results["variants"]["t85"]["sprint-planning"][0]["review_load"] == full["review_load"]
    flags = results["items"][0]["flags"]
    assert set(flags) == {"full", "baseline", "t60", "t85", "t95"}


def test_no_baseline_and_no_sweep(tmp_path) -> None:
    results = json.loads(
        (_run(tmp_path, thresholds=(), no_baseline=True) / "results.json").read_text()
    )
    assert set(results["variants"]) == {"full"}


def test_flag_score() -> None:
    from evaluation.scoring import flag_score

    f = flag_score([True, True, False, False], [True, False, True, False])
    assert (f.precision, f.recall, f.review_load, f.unflagged_precision) == (0.5, 0.5, 0.5, 0.5)
    none = flag_score([False, False], [False, False])
    assert none.precision is None and none.recall is None and none.unflagged_precision == 1.0
    import pytest

    with pytest.raises(ValueError):
        flag_score([True], [True, False])


def test_wrong_items_include_bad_owners_and_unmatched() -> None:
    ref = {"action_items": [{"task": "Send the budget report", "owner": "Ravi", "due_date": None}]}
    pred = {
        "decisions": [{"decision_text": "Adopt Postgres"}],
        "action_items": [
            {"task_text": "Send budget report", "owner": "Anita", "due_date": None},
        ],
    }
    s = score_meeting("m", ref, pred, evidence_ok=[True, True], flags=[False, True])
    assert s.wrong == [True, True]  # unmatched decision; matched task with the wrong owner
    assert s.flags.flagged_wrong == 1 and s.flags.recall == 0.5
    loose = score_meeting(
        "m", ref, pred, evidence_ok=[True, True], flags=[False, True], owners_annotated=False
    )
    assert loose.wrong == [True, False] and loose.owner_accuracy is None


def test_human_report_joins_judgements(tmp_path) -> None:
    import csv

    from evaluation import human

    out = _run(tmp_path)
    rows = list(csv.DictReader((out / "review.csv").open()))
    judged = [r for r in rows if r["id"]]
    for k, r in enumerate(judged):
        r["human_faithful"] = "no" if k == 0 else "yes"
    with (out / "review.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    text = human.report(out)
    assert f"{len(judged)} of {len(judged)} extracted items judged" in text
    scores = human.score_variants(
        json.loads((out / "results.json").read_text())["items"],
        human.judgements(out / "review.csv"),
    )
    assert scores["baseline"].unfaithful == 1 and scores["baseline"].flag_recall == 0.0
    assert scores["baseline"].unflagged_unfaithful_rate == 1 / len(judged)
    assert (out / "human_report.md").exists()


def test_agreement_between_annotators(tmp_path) -> None:
    from evaluation import agreement

    a = {
        "decisions": [{"decision": "Use Supabase for auth"}],
        "action_items": [
            {"task": "Send the budget report", "owner": "Ravi", "due_date": "2026-11-20"},
            {"task": "Book the demo room", "owner": "Anita", "due_date": None},
        ],
    }
    b = {
        "decisions": [{"decision": "Supabase will be used for auth"}],
        "action_items": [
            {"task": "Send budget report", "owner": "Ravi Kumar", "due_date": "2026-11-21"},
        ],
    }
    r = agreement.compare("m", a, b)
    assert r.decision_f1 == 1.0 and r.action_f1 == 2 / 3
    assert r.owner_agreement == 1.0 and r.date_agreement == 0.0
    d = tmp_path / "m"
    d.mkdir()
    (d / "notes.json").write_text(json.dumps(a))
    assert "No meeting has a second annotation" in agreement.report(tmp_path)
    (d / agreement.SECOND).write_text(json.dumps(b))
    text = agreement.report(tmp_path)
    assert "| m |" in text and "| all |" in text


def test_paper_tables_from_runs_bench_and_capture(tmp_path) -> None:
    """EVAL: evaluation.tables builds the paper's tables (Markdown and LaTeX)."""
    from evaluation import tables

    out = _run(tmp_path / "runs", thresholds=(60, 85))
    bench = tmp_path / "bench.txt"

    def line(audio, transcribe, peak, device="cuda", analyse_failed=None):
        stages = {
            "decode": {"seconds": 1.0, "peak_gpu_mib": None},
            "transcribe": {"seconds": transcribe, "peak_gpu_mib": peak},
            "analyse": {"seconds": 120.0 if analyse_failed else 30.0, "peak_gpu_mib": peak + 4000},
        }
        r = tables.json.dumps(
            {
                "audio_seconds": audio,
                "stages": stages,
                "rtf_transcribe": transcribe / audio,
                "rtf_speech_total": (transcribe + 1) / audio,
                "gpu_peak_mib": peak + 4000,
                "whisper_model": "large-v3-turbo",
                "compute_type": "int8_float16",
                "llm": "qwen2.5:7b-instruct-q4_K_M",
                "device": device,
                "diarize_device": device,
                "analyse_failed": analyse_failed,
            }
        )
        return f"noise\nBENCH {r}\n"

    cpu = line(605, 300, 0, device="cpu")
    timed_out = line(601, 31, 2000, analyse_failed="ProviderError")
    bench.write_text(
        line(600, 30, 2000) + line(602, 32, 2100) + timed_out + line(1800, 90, 2200) + cpu
    )
    airgap = tmp_path / "report.txt"
    airgap.write_text(
        "Packets on the MeetWise network: 5321\n"
        "Packets with a public (internet) endpoint: 0\n"
        "Ollama connections to public addresses: 0\nRESULT: no outbound traffic\n"
    )
    text = tables.build({"ami": out}, [bench], airgap, tmp_path / "paper")
    assert "## Main result: ami" in text and "| Flag recall |" in text
    assert "| 60 |" in text and "| 85 |" in text
    assert "| 10.0 | 3 |" in text and "| 30.0 | 1 |" in text  # three GPU runs of the 10-min file
    row10 = next(r for r in text.splitlines() if r.startswith("| 10.0 |"))
    assert "| 30.00 ± 0.00 |" in row10  # the timed-out analysis is not averaged in
    assert row10.endswith("| 1/3 |")
    assert "| 0.0516 ± 0.0016 |" in row10 and "| 6033 ± 58 |" in row10  # RTF 4 digits, MiB whole
    assert "1 run(s) that fell back to the CPU are left out" in text
    assert "| Packets with an internet endpoint | 0 |" in text
    assert "## Speech recognition" not in text  # the fake run has no WER
    results = json.loads((out / "results.json").read_text())
    results["summary"]["full"]["wer"] = {
        "mean": 0.182,
        "sd": 0.021,
        "min": 0.15,
        "max": 0.2,
        "n": 3,
    }
    (out / "results.json").write_text(json.dumps(results))
    text = tables.build({"ami-asr": out}, [], None, tmp_path / "paper2")
    assert "## Speech recognition" in text and "| ami-asr | 1 | 0.182 ± 0.021 |" in text
    tex = (tmp_path / "paper" / "paper_tables.tex").read_text()
    assert r"\toprule" in tex and r"$\pm$" in tex and "tab:main-ami" in tex


def test_wer_scores_spoken_words_not_timestamps_or_speaker_labels() -> None:
    """The AMI reference is "[mm:ss] Role: words" lines and the recogniser's is "Speaker 1: words";
    the stamps and labels are not speech and must not count as errors."""
    from evaluation.scoring import spoken_text

    ref = "[00:01] Project Manager: Okay, let's start.\n[01:02:03] Marketing Expert: Sure."
    hyp = "Speaker 1: okay let's start\nSPEAKER_02: sure"
    assert spoken_text(ref) == "Okay, let's start. Sure."
    assert word_error_rate(spoken_text(ref), spoken_text(hyp)) == 0.0
    assert spoken_text("no labels at all") == "no labels at all"


def test_embedding_similarity_is_a_second_route_to_a_match() -> None:
    """Abstractive references share few words with extractions (AMI); a similarity function
    (embedding cosine in run.py) matches them when it reaches SIM_THRESHOLD."""
    refs, preds = ["The remote will be sold for 25 Euro."], ["Set the selling price at 25 euros"]
    assert match_items(refs, preds) == []  # word overlap alone misses it
    sim = {("The remote will be sold for 25 Euro.", "Set the selling price at 25 euros"): 0.86}
    matched = match_items(refs, preds, similarity=lambda a, b: sim.get((a, b), 0.0))
    assert len(matched) == 1 and matched[0].score == 0.86
    low = match_items(refs, preds, similarity=lambda a, b: 0.79)
    assert low == []


def test_plurals_count_as_the_same_word() -> None:
    assert overlap("send the slides", "send the slide") == 1.0
    assert overlap("25 euros", "25 euro") == 1.0


def test_a_failed_analysis_is_scored_as_no_notes(tmp_path, monkeypatch) -> None:
    """A model reply that stays invalid after repairs fails that run (E-AI-01), not the whole
    evaluation: the run counts as failed and scores as empty notes."""
    from app.services.analysis_pipeline import AnalysisInvalid

    async def broken(*a, **kw):
        raise AnalysisInvalid("action_items.0.due_date: date_parsing")

    monkeypatch.setattr(eval_run, "run_analysis", broken)
    results = json.loads((_run(tmp_path, runs=2) / "results.json").read_text())
    rows = results["variants"]["full"]["sprint-planning"]
    assert [r["failed"] for r in rows] == [1, 1]
    assert rows[0]["action_recall"] == 0.0 and rows[0]["llm_calls"] is None
    assert results["summary"]["full"]["failed"]["mean"] == 1.0


def test_speech_first_then_notes_and_failed_transcription_is_skipped(tmp_path, monkeypatch) -> None:
    """--stt transcribes every meeting first and frees the speech models before the LLM runs;
    a meeting whose transcription fails is skipped, never scored on its reference transcript."""
    import shutil

    from app.services.providers.base import ProviderError

    gold = tmp_path / "gold"
    for mid in ("ok", "broken"):
        shutil.copytree(eval_run.GOLD / "sprint-planning", gold / mid)
        meta = json.loads((gold / mid / "meta.json").read_text())
        meta["audio"] = "meeting.wav"
        (gold / mid / "meta.json").write_text(json.dumps(meta))
    reference = (gold / "ok" / "transcript.txt").read_text()
    calls = []

    async def fake_transcribe(path):
        calls.append(path.parent.name)
        if path.parent.name == "broken":
            raise ProviderError("E-STT-01", "CUDA failed with error out of memory")
        return reference

    released = []
    monkeypatch.setattr(eval_run, "transcribe", fake_transcribe)
    monkeypatch.setattr(eval_run, "release_speech_models", lambda: released.append(len(calls)))
    out = _run(tmp_path / "runs", gold=gold, stt=True)
    results = json.loads((out / "results.json").read_text())
    assert sorted(calls) == ["broken", "ok"] and released == [2]  # all speech first, then free
    assert set(results["variants"]["full"]) == {"ok"}
    assert results["variants"]["full"]["ok"][0]["wer"] == 0.0
    assert "out of memory" in results["stt_failed"]["broken"]


def test_release_speech_models_clears_the_caches() -> None:
    from app.services.providers import faster_whisper as fw
    from app.services.providers import pyannote_diarizer as pd

    fw._MODELS[("m", "cpu", "int8")] = object()
    pd._PIPELINES["p"] = object()
    eval_run.release_speech_models()
    assert not fw._MODELS and not pd._PIPELINES
