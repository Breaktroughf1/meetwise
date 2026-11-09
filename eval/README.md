# Evaluation (after the demo; DL-06 / DL-07)

Method: `docs/14-test-and-ai-evaluation.md` §4.

- `gold/` — reference transcripts and reference notes (JSON) for 12 meetings. Audio is NOT committed (`gold/audio/` is git-ignored); keep consent records outside the repo.
- `scripts/run.py` — runs each gold meeting through the pipeline with fixed settings (model, prompt version, temperature 0.2), 3 runs each.
- `scripts/score.py` — WER (jiwer), action-item/decision precision, recall, F1, owner and due-date accuracy; writes `reports/<date>-<prompt_version>.md`.
- `reports/` — results, used in the academic report.
