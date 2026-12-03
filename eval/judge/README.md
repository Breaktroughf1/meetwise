# Human faithfulness judgements (paper data)

The annotators' judgements behind the paper's human results (`eval/RESULTS.md` §3 and §9). These are
the only part of the evaluation that cannot be regenerated: the runs and tables can be rebuilt
from the AMI zip and the tagged code (`scripts/paper.sh`), the judgements cannot.

| File | Content |
| --- | --- |
| `ami-A.csv` | First annotator, all extracted items of run 1 on AMI reference transcripts (run `20261128T180059Z`, 135 items) |
| `asr-A.csv` | First annotator, all extracted items of run 1 on recognised speech (run `20261129T221320Z`, 126 items) |
| `own-A.csv` | First annotator, the pilot meeting (run `20261128T185607Z`, 6 items; a scripted role-play, not reported as a result) |
| `ami-B.csv`, `asr-B.csv` | Second annotator, a random 20% sample of the same items (`--sample 0.2 --seed 7`), judged independently |

**Columns:**
- `id`: the item's id in the run's `results.json`.
- `meeting`, `run` and `kind`.
- The extracted item, as `extracted`, `owner`, `due_date` and `evidence`.
- `human_faithful`: `yes` if the meeting supports the item, with its owner and due date; `no`
  otherwise.
- `note`: free text.

**How they were made:** with `./meetwise eval judging sheet` (MeetWise v1.4.0). The sheets are
blind: they hide the system's flag, its match to the reference and its score. Annotators judged
against the meeting's reference transcript (`eval/gold-ami/<meeting>/transcript.txt`, imported
with `python -m evaluation.ami`).
- Agreement: `./meetwise eval judging kappa ami-A.csv ami-B.csv`.
- Merging into a run: `./meetwise eval judging merge <run> ami-A.csv`.

**Annotators:** first annotator (`*-A.csv`) Noeal Rajeev Thaleeparambil (N.R.T.); second annotator
(`*-B.csv`) Abiya Biju (A.B.). Both are authors of the paper and judged independently.

**Licence:**
- **AMI text:** the `extracted` and `evidence` columns contain model output and quotations derived
  from the AMI Meeting Corpus (CC BY 4.0). If you reuse them, cite Carletta et al. (2005), "The AMI
  Meeting Corpus: A Pre-announcement", MLMI.
- **Judgements:** under the repository's licence.
