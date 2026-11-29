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

## Public data: AMI Meeting Corpus

For a reproducible public part of the gold set, import AMI meetings (CC BY 4.0):

1. Download the manual annotations `ami_public_manual_1.6.2.zip` (about 23 MB) from
   https://groups.inf.ed.ac.uk/ami/download/.
2. Import them:

   ```bash
   cd backend
   uv run python -m evaluation.ami ~/Downloads/ami_public_manual_1.6.2.zip --out ../eval/gold-ami
   uv run python -m evaluation.run --gold ../eval/gold-ami --runs 3
   ```

This writes 140 meetings in this folder's format:
- **Transcript:** the hand-corrected words, merged by time and labelled with each speaker's
  scenario role.
- **Reference notes:** the decisions and actions from the AMI abstractive summary. The owner is the
  role an action starts with ("The project manager will …"); actions with a group or two roles as
  owner have none. AMI has no due dates, so all are null.

Other options:
- `--meetings ES2008a,TS3003c` or `--limit 20` import a subset.
- `--audio-dir` points `audio` at the AMI headset mixes (`<id>.Mix-Headset.wav`) for WER.

The import is git-ignored (`eval/gold-ami*/`). Cite Carletta et al. (2005) when you use it.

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

Matching is automatic (docs/14 §4.4), and a pair counts as a candidate on either route:
- content-word overlap (Dice ≥ 0.6, plurals reduced to the singular);
- embedding similarity (cosine ≥ 0.80 with the local `nomic-embed-text`; set it with
  `--sim-threshold`, or use word overlap only with `--lexical`).

The embedding route matters for abstractive references such as AMI's, which rarely share words
with an extraction. A run whose analysis fails (invalid output after repairs) is counted in
`failed` and scored as empty notes, as a user would see an error.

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

## Systems numbers (paper)

Run these on the GPU machine, with the stack up (`./meetwise up --gpu --diarize`) and
`AIRGAPPED=true`.

### Per-stage time, real-time factor and peak GPU memory

Use one recording each of about 10, 30 and 60 minutes:

```bash
./meetwise bench meeting-10min.m4a
./meetwise bench meeting-30min.m4a
./meetwise bench meeting-60min.m4a
```

Each run reports:
- the cold start (models loading) separately;
- wall time for the decode, transcribe, diarize and analyse stages;
- the real-time factor for transcription alone and for all speech stages (time ÷ audio length;
  below 1 is faster than real time);
- peak GPU memory per stage, plus the idle baseline.

GPU memory is read from `nvidia-smi` for the whole device, so the analyse stage includes Ollama's
model. Report the machine (GPU, CPU, RAM), the Whisper model and compute type and the LLM: the
JSON line printed after `BENCH ` includes the models. Run each recording 3 times and report
mean ± sd; the first run after `up` is slower. Use `--no-llm` to time the speech stages only.

### Air-gap evidence

```bash
sudo apt-get install -y tcpdump
./meetwise airgap-capture
```

While the capture runs, process a meeting end to end: upload, transcription, speaker detection,
notes, then Ask and search. Press Ctrl-C when the notes are ready.

The capture covers every packet on the MeetWise Docker network, which container traffic leaving
the machine has to cross. It also samples the host's Ollama process for connections to public
addresses. It keeps packet headers only (96 bytes each), so no meeting content is stored. The
output folder `airgap-<time>/` holds `capture.pcap` and `report.txt`. A clean run ends with
`RESULT: no outbound traffic`.

Limits to state in the paper:
- The capture shows that nothing left during this run; `AIRGAPPED=true` start-up checks are what
  prevent it by configuration.
- DNS lookups made by Docker's built-in resolver happen on the host, outside the bridge.
- For the strongest claim, also run once with the network cable unplugged and show that
  processing still completes.
