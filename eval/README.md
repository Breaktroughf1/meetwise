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
uv run python -m evaluation.run                   # providers from backend/.env, 3 runs each
uv run python -m evaluation.run --stt             # also transcribe gold audio and score WER
uv run python -m evaluation.human ../eval/runs/<timestamp>   # after annotators fill review.csv
uv run python -m evaluation.agreement             # inter-annotator agreement
```

### What one run measures

Each meeting is analysed once per run, with the model and prompt version from the backend at
temperature 0.2. That one output is then scored several ways, so the comparison is paired:

- **`baseline`:** Baseline A, no verification. The model's output as returned: its owners and
  computed due dates are kept, and nothing is flagged.
- **`full`:** the system as shipped. The evidence check (threshold 85, quotes of at least 4 words),
  the owner check and the deterministic date resolver are applied.
- **`t60` … `t95`:** the full system re-checked at each evidence threshold, for the sensitivity
  sweep. Set the values with `--thresholds 60,70,85`, or pass `--thresholds ''` to skip the sweep.

Use `--no-baseline` to leave out Baseline A.

Verification does not delete items. It marks them *Needs review*, so decision and action F1 are
the same in every variant; owner and date accuracy can differ. The flag metrics count an item
as **wrong** when it matches no gold item, or when it is an action item whose owner or due date
is wrong:

- **flag precision:** the share of flagged items that are wrong;
- **flag recall:** the share of wrong items that are flagged;
- **review load:** the share of items flagged;
- **unflagged precision:** the share of unflagged items that are right.

Meetings whose `meta.json` sets `"owners_annotated": false` (for example a public corpus without
owners or dates) are left out of owner and date accuracy.

### Outputs

Each run writes `eval/runs/<timestamp>/`, which is git-ignored:

- `results.json`: every metric per meeting, run and variant, plus every item's flag in each variant.
- `report.md`: the Baseline A vs full system table, the threshold table and the docs/14 §4.1
  targets. Values are mean ± sd over meetings and runs.
- `review.csv`: every extracted item and every miss, for annotators to fill in:
  - `human_confirm`: is the automatic match right (docs/14 §4.4)?
  - `human_faithful`: is the item, with its owner and due date, supported by the meeting (yes/no)?

Matching is automatic, by content-word overlap (Dice ≥ 0.6).

### Faithfulness judged by annotators

After `human_faithful` is filled in, `evaluation.human` writes `human_report.md` with these columns
for every variant:

- **Unfaithful:** the share of judged items that are not supported by the meeting.
- **Unfaithful and unflagged:** wrong items shown as if they were trustworthy, the main harm the
  system addresses.
- **Flag precision and recall:** measured against the annotators' judgements.

### Inter-annotator agreement

A second annotator writes `notes.annotator2.json` next to `notes.json`, in the same format and
without looking at the first annotation. `evaluation.agreement` then reports, per meeting and
pooled:

- decision and action-item F1 between the two annotators;
- owner and due-date agreement on the matched items.
