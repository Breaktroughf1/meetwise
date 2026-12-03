# Paper checklist: what the submission needs

This is the evaluation plan for the MeetWise paper (docs/14 §4.6), with what's done and what's
left; the results draft is `eval/RESULTS.md`. Every number in the paper should come from a command below, run on a tagged release.
Report that tag and the prompt version (`analysis-v1.2`).

## 1. Status

| # | Requirement | Tool | Status | Who |
| --- | --- | --- | --- | --- |
| 1 | Own gold set: 12 meetings minimum, 30 if possible, with audio for WER | `eval/gold/<meeting>/` (format in README) | **Pilot only** (owner decision): AMI test split is the dataset | — |
| 2 | Public data for reproducibility | `python -m evaluation.ami` (140 AMI meetings) | **Done** (test split, 20 meetings) | — |
| 3 | Second annotator on at least 4 own meetings, with agreement reported | Faithfulness double-judged instead (row 5) | **Done** | — |
| 4 | Baseline A (no verification) vs full system, 3 runs each | `python -m evaluation.run` | **Done** (AMI, 20 × 3) | — |
| 5 | Faithfulness judged by annotators | Blind sheets, merge and Cohen's κ: `./meetwise eval judging sheet\|merge\|kappa`; then `python -m evaluation.human` | **Done**: 261 items, κ = 1.00 on 52 | — |
| 6 | Evidence threshold 60–95 | Same run (`--thresholds`) | **Done** | — |
| 7 | Systems numbers on 10, 30 and 60-minute meetings | `./meetwise bench` | **Done** (v1.4.0, RTX 3070 Laptop) | — |
| 8 | No outbound connections in air-gapped mode | `./meetwise airgap-capture` | **Done**: 0 of 61,774 packets outbound (v1.4.0) | — |
| 9 | Air-gapped mode enforced in code | AUD-01 (v1.3.2) | **Done** | — |
| 10 | Citable software | `CITATION.cff`; Zenodo DOI | **Done**: [10.5281/zenodo.24766534](https://doi.org/10.5281/zenodo.24766534) (v1.4.2) | — |

## 2. Run order

### One script: prepare, run and record

On the GPU machine, with Ollama installed and running and `AIRGAPPED=true` in `backend/.env`:

```bash
scripts/paper.sh --check    # is this machine ready? (GPU, Ollama models, tcpdump, AMI zip, disk)
scripts/paper.sh            # everything automatic, about 5 hours on an 8 GB GPU
```

It finds the AMI zip in `~/Downloads` and asks for sudo once, for the packet capture. Then it:
1. starts MeetWise with the GPU and speaker detection;
2. imports the AMI test split and downloads its audio, plus AMI meetings of about 10, 30 and 60
   minutes;
3. runs Baseline A vs full system with the threshold sweep, 3 runs, on AMI and on the own set;
4. measures WER on the AMI audio, end to end;
5. runs the systems benchmark and an analysis run under packet capture;
6. writes `eval/paper/paper_tables.md` and `paper_tables.tex`, with a log.

`--full-ami` covers all 140 AMI meetings, for owner accuracy with more items. The script ends by
listing the steps only people can do, and `bash eval/paper/rebuild-tables.sh` adds their
judgements to the tables.

### Step by step

Run everything on one tagged release with `AIRGAPPED=true`, local models only:
`large-v3-turbo` with `int8_float16`, `qwen2.5:7b-instruct-q4_K_M`, and pyannote community-1.

1. **Annotate the own meetings.** Record with every participant's consent. Correct the transcript
   by hand, write `notes.json` (README §format), and have a second annotator write
   `notes.annotator2.json` for at least 4 meetings, without looking at the first.
2. **Agreement:**
   ```bash
   cd backend && uv run python -m evaluation.agreement
   ```
   docs/14 targets ≥ 0.85. Settle disagreements and log them.
3. **Main comparison and threshold sweep,** run separately on the own gold set (with WER) and on
   AMI:
   ```bash
   uv run python -m evaluation.run --runs 3 --stt
   uv run python -m evaluation.run --runs 3 --gold ../eval/gold-ami
   ```
4. **Human faithfulness:** annotators fill `human_faithful` (and `human_confirm`) in each run's
   review.csv, then run:
   ```bash
   uv run python -m evaluation.human ../eval/runs/<run>
   ```
5. **Systems:** run each recording 3 times, then the air-gap capture:
   ```bash
   ./meetwise bench meeting-10min.m4a
   ./meetwise bench meeting-30min.m4a
   ./meetwise bench meeting-60min.m4a
   ./meetwise airgap-capture
   ```
   Also process one meeting with the network unplugged.

## 3. Tables and figures

1. **Datasets:** meetings, minutes, speakers and reference items, for the own set and AMI.
2. **Agreement:** decision and action F1, owner and date agreement.
3. **Main result:** Baseline A vs full system, mean ± sd. Columns:
   - decision and action P/R/F1;
   - owner and date accuracy;
   - flag precision and recall;
   - review load;
   - unflagged precision;
   - unfaithful items, and unfaithful items shown without a flag.
4. **Threshold sweep:** flag precision and recall, review load and unflagged precision for 60–95.
   This works well as a plot with flag recall against review load.
5. **WER** on the own set, clean vs noisy.
6. **Systems:** per-stage seconds, real-time factor and peak GPU memory for 10, 30 and 60 minutes,
   plus the hardware.
7. **Air-gap:** packets captured, and packets to internet endpoints (expected 0).
8. **Error analysis:** examples of missed tasks, false tasks, wrong owners and wrong dates, from
   review.csv.

## 4. What the paper must say plainly

- **Verification flags items and never deletes them.** F1 is therefore the same with and without
  it, and the gain shows in flagged errors, owner and date accuracy, and errors shown without a
  flag.
- **AMI references come from abstractive summaries.** Owners are roles (and the role phrase is
  removed from the reference task), there are no dates, and matching is word overlap (Dice ≥ 0.6)
  or embedding cosine ≥ 0.80 (`nomic-embed-text`), confirmed by a person in review.csv. Report
  the failed-run share.
- **Limitations:**
  - the size of the own set;
  - role-play recordings;
  - English only;
  - one local LLM;
  - token counts estimated at 4 characters per token;
  - the browser-side Sentry setting is not covered by the air-gap check (it is off by default).
- **Review mode:** if the venue uses double-blind review, link an anonymised copy of the
  repository (e.g. anonymous.4open.science), not this one.

## 5. Draft statements

**Code availability.** MeetWise is open source under the GNU AGPL-3.0 at
https://github.com/Breaktroughf1/meetwise (release vX.Y.Z; DOI to be added). The evaluation
harness, AMI importer, benchmark and capture scripts are in `backend/evaluation/` and `scripts/`.

**Data availability.** The AMI Meeting Corpus is available under CC BY 4.0 from the University of
Edinburgh; our import is reproducible with `evaluation.ami`. Our own recordings are not released
because they contain participants' voices. Their reference annotations [are / are not] released
in `eval/gold/`.

**Ethics.** All own recordings were made with the informed consent of every participant. They
were processed only on local hardware with no data leaving the machine (verified by packet
capture), and audio is kept outside the repository.

## 6. References to cite

```bibtex
@inproceedings{carletta2005ami,
  title     = {The {AMI} Meeting Corpus: A Pre-announcement},
  author    = {Carletta, Jean and others},
  booktitle = {Machine Learning for Multimodal Interaction (MLMI)},
  pages     = {28--39},
  year      = {2005},
  publisher = {Springer}
}
```

Also cite the software you run: Whisper (Radford et al., 2023), faster-whisper/CTranslate2,
pyannote.audio (Bredin, 2023, and the community-1 model card), Qwen2.5 (Qwen Team, 2024), Ollama,
nomic-embed-text, and RapidFuzz.
