# AI evaluation (M4, docs/14 §4)

`gold/` holds the gold set (12 meetings, DL-06; annotated by the owner, double-reviewed). One
folder per meeting:

| File | Content |
| --- | --- |
| `meta.json` | `title`, `meeting_date` (ISO; anchors relative dates), `participants`, optional `audio` (file name in the folder, for WER), `source`, `annotators`, `notes` |
| `transcript.txt` | Human-corrected reference transcript, one line per utterance: `Name: text` (optional `[mm:ss]` prefix). Used for WER and as the input when no audio is scored |
| `notes.json` | Reference notes (annotation guide §4.3): `decisions` [{`decision`, `evidence`}], `not_decisions` [suggestions or rejected ideas that must not become decisions], `action_items` [{`task`, `owner` or null, `due_date` ISO or null, `due_date_text` or null, `evidence`}], `open_questions` |

`sprint-planning/` is the first entry (synthetic role-play script, text only). Recordings with real
voices must have every speaker's consent, and must not be committed if they contain personal
matters; keep them outside the repository and point `audio` at a local copy.

## Run

```bash
cd backend
uv run python -m evaluation.run --fake --runs 1   # offline check of the harness
uv run python -m evaluation.run                   # real providers from backend/.env, 3 runs each
uv run python -m evaluation.run --stt             # also transcribe gold audio and score WER
```

Each run writes `eval/runs/<timestamp>/` (git-ignored): `results.json` (every metric per run),
`report.md` (summary against the docs/14 §4.1 targets) and `review.csv` (every candidate match
and every miss, with an empty `human_confirm` column for the human check in docs/14 §4.4).
Matching is automatic by content-word overlap (Dice ≥ 0.6); the faithfulness number is the
automatic evidence check, a proxy for the human audit. Settings per run: the model and prompt
version from the backend, temperature 0.2.
