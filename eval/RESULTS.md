# Results: draft for the paper

Draft text for the paper's Results and Error analysis sections. Every number comes from
`eval/paper/paper_tables.md`, written by `scripts/paper.sh` on an RTX 3070 Laptop GPU (8 GB) with
`AIRGAPPED=true`. The models are faster-whisper `large-v3-turbo` (int8_float16), pyannote
`speaker-diarization-community-1`, and Ollama `qwen2.5:7b-instruct-q4_K_M` with a 16,384-token
context. The prompt is `analysis-v1.2`. Code and data: MeetWise v1.4.2, archived at https://doi.org/10.5281/zenodo.24766534
(`eval/judge/` holds the human judgements).

**Status:** every number is final. The own meeting is reported as a pilot only (owner decision,
2026-12-02), and the independence of the second annotation is confirmed.

---

## 1. Setup

**Data.**
- **AMI test split:** the standard 20 scenario meetings (ES2004, ES2014, IS1009, TS3003 and
  TS3007, sessions a–d), used with the AMI manual annotations 1.6.2, CC BY 4.0.
- **Reference notes:** AMI's abstractive summaries supply the decisions (94) and the actions (30).
  An action's owner is the role its sentence starts with; 15 of the 30 actions have one. AMI
  summaries give no due dates, so the correct due date is always "none".

**Conditions.** Both conditions score the same model output, so the comparison is paired:
- **Baseline A:** the raw model output, with no verification.
- **Full system:** that output after evidence verification (RapidFuzz `partial_ratio` ≥ 85 on
  quotes of at least 4 words), the owner and date checks, and the needs-review flag.

Each meeting was processed 3 times. Values are the mean ± standard deviation over meetings, where
each meeting's value is averaged over its runs.

**Matching.** A predicted item matches a reference item, one to one, when either:
- their content-word overlap (Dice coefficient, plurals stemmed) is at least 0.6, or
- their `nomic-embed-text` cosine similarity is at least 0.80.

The embedding route is needed because AMI's references are abstractive. For actions, the subject
is removed before matching ("The project manager will email the slides" becomes "Email the
slides"), because the owner is scored separately.

**Flags.** A flagged item counts as a correct flag when the item does not match a reference item,
or its owner or due date is wrong.
- **Flag precision** is the share of flags that are correct.
- **Flag recall** is the share of wrong items that are flagged.
- **Review load** is the share of items flagged.
- **Unflagged precision** is the precision of the items a user would accept without review.

## 2. Main result (AMI reference transcripts, 20 meetings × 3 runs)

| Metric | Baseline A | Full system |
| --- | --- | --- |
| Decision F1 | 0.227 ± 0.276 | 0.227 ± 0.276 |
| Action F1 | 0.204 ± 0.264 | 0.204 ± 0.264 |
| Owner accuracy | 0.700 ± 0.433 | 0.700 ± 0.433 |
| Date accuracy | 0.840 ± 0.374 | **1.000 ± 0.000** |
| Flag precision | – | 0.858 ± 0.182 |
| Flag recall | 0.000 | 0.830 ± 0.168 |
| Review load | 0.000 | 0.759 ± 0.172 |
| Unflagged precision | 0.194 ± 0.206 | 0.344 ± 0.413 |
| Failed runs | 0 | 0 |

**Draft text.**

Verification doesn't add or remove items, so decision and action F1 are identical in both
conditions by construction. Its effect shows in the fields it controls and in the flags.

Date accuracy rises from 0.840 to 1.000. In about 16% of action items (averaged over meetings), the model gave a due date that
appears nowhere in the meeting. The date resolver accepts a date only with evidence from the
transcript, so every one of those invented dates was removed and set to null with needs-review.

Owner accuracy is unchanged at 0.700. Owners the model named were already speaker roles in the
transcript, so the owner check had nothing to remove.

Items a user would accept without review are correct almost twice as often: 0.344 against 0.194.
The flags reach a precision of 0.858 and a recall of 0.830, at the cost of a review load of 0.759:
about three in four items are sent for review.

**Read the flag numbers against chance.** On AMI, most predicted items count as "wrong" against
the reference. Baseline precision is 0.194, so about 81% of items don't match. A flagger that
picked items at random, at the same review load, would score a flag precision of about 0.81 and a
flag recall of about 0.76. The full system's 0.858 and 0.830 are 5 and 7 points above that level.

The main reason is the reference, not the verifier. AMI's abstractive summaries are short and
selective: 4.7 decisions and 1.5 actions per meeting. A decision that was really taken in the
meeting, quoted word for word, still counts as "wrong" when the summary leaves it out.

Evidence verification tests faithfulness to the transcript, not agreement with a summary. The
reference-based flag numbers are therefore a conservative proxy. The faithfulness question itself
is answered by the annotators' judgements in §3.

> These numbers do not show that verification makes the notes more accurate against a reference
> summary. What they show:
> - It removes every invented due date.
> - It roughly doubles the precision of what users accept unchecked.
> - It flags wrong items somewhat above chance, at a high review cost. §3 shows that this comes
>   from the completeness rule on action items, not from quote matching.

## 3. Faithfulness judged by annotators

Annotators judged each extracted item of run 1 (135 items on reference transcripts, 126 on
recognised speech) against the meeting transcript. An item was marked faithful when the meeting
supports it, with its owner and due date. Judging was blind: the sheets hid the system's flags,
its match to the reference and its score.

| Human-judged | Reference transcripts | | Recognised speech | |
| --- | --- | --- | --- | --- |
| | Baseline A | Full system | Baseline A | Full system |
| Unfaithful items | 0.437 | 0.437 | 0.460 | 0.460 |
| **Unfaithful and shown without a warning** | **0.437** | **0.067** | **0.460** | **0.095** |
| Flag precision | – | 0.472 | – | 0.495 |
| Flag recall | 0.000 | 0.847 | 0.000 | 0.793 |
| Items flagged (derived) | 0 | 0.784 | 0 | 0.737 |
| Random flagging at the same rate: unfaithful and unwarned (derived) | | 0.094 | | 0.121 |

**Agreement.** A second annotator (A.B.) independently judged a random 20% sample of the same items
(27 on reference transcripts, 25 on recognised speech), drawn with a fixed seed. Agreement was
complete: 52 of 52 items (Cohen's κ = 1.00 on both sets; reference transcripts 15 faithful and 12
unfaithful, recognised speech 10 and 15).

The second annotator worked independently, without seeing the first annotator's answers or the
system's flags. Both annotators are authors: N.R.T. judged all items, A.B. the sample. Agreement was measured on a small sample (52 items)
and was complete, so it may overstate agreement on harder items; a larger overlap would make the
estimate more precise.

**Where the flags come from.** The flag has two independent causes:
- **Completeness rule (action items only):** an action item is always sent for review when its
  owner can't be verified or its due date has no words in the transcript. A null value is never
  silently accepted (rule BR-09 and the date rule). AMI's meetings name no due dates, so this rule
  flagged every action item.
- **Evidence check (decisions and action items):** the item's quote must match the transcript
  (RapidFuzz `partial_ratio` ≥ 85, at least 4 words). Decisions are flagged by this check alone,
  so only decisions show how well it detects unfaithful content.

Broken down by kind (human-judged, run 1):

| | Items | Unfaithful | Flagged | Flag precision | Flag recall | Unflagged and faithful |
| --- | --- | --- | --- | --- | --- | --- |
| Actions, reference transcripts | 58 | 31 (0.534) | 58 (1.000) | 0.534 | 1.000 | – |
| Decisions, reference transcripts | 77 | 28 (0.364) | 48 (0.623) | 0.396 | 0.679 | 20 of 29 (0.690) |
| Actions, recognised speech | 50 | 30 (0.600) | 50 (1.000) | 0.600 | 1.000 | – |
| Decisions, recognised speech | 76 | 28 (0.368) | 43 (0.566) | 0.372 | 0.571 | 21 of 33 (0.636) |

**Draft text.**

Judged by people, 44% of the items the 7B model extracts from AMI reference transcripts are not
supported by the meeting, and 46% on recognised speech. Action items are worse than decisions:
53% and 60% of action items are unfaithful, against 36% and 37% of decisions. Without
verification, every one of them reaches the user looking as trustworthy as the rest.

With verification, the share of items that are unfaithful **and** shown without a warning falls
from 0.437 to 0.067 on reference transcripts, and from 0.460 to 0.095 on recognised speech.

**The two mechanisms contribute very differently.**
- **Completeness rule:** this is what does the work. It flags every action item in AMI, which
  has no due dates, so no unfaithful action item reaches the user unwarned. The price is that
  every faithful action item (27 and 20) is sent for review too.
- **Evidence check:** on decisions, where it acts alone, it is barely better than chance.
  - *Reference transcripts:* it flags 62% of decisions with a precision of 0.396, against a base
    rate of 0.364 unfaithful. Recall is 0.679, against 0.623 for a random flagger at the same rate.
  - *Recognised speech:* precision is 0.372 against a base rate of 0.368, and recall 0.571 against
    0.566. No better than chance.
  - *Decisions it lets through:* 9 of 29 and 12 of 33 are unfaithful, almost the same share as
    among all decisions.

**What this means.** A verbatim quote check confirms that the model quoted the meeting. It does
not confirm that the decision follows from the quote. Unfaithful decisions in our data quote real
sentences; what's wrong is the claim built on them (see §9).

The paper's verification result therefore rests on the evidence-bound fields and the completeness
rule, not on quote matching:
- invented due dates are removed (§2);
- incomplete action items are never shown as final.

Detecting unfaithful decisions needs a semantic check, such as entailment between the quote and
the claim, which we leave to future work.

**Comparison with the reference-based metrics.** Human judgement gives a very different picture
from §2. Against AMI's summaries, about 81% of items count as wrong; people found 44% unfaithful.
The rest are true statements that the short summaries leave out. The reference-based flag
precision (0.86) mostly reflects that base rate, not the precision of the flags.

**Scope.** Human judgements cover run 1 only. The automatic metrics average 3 runs.

## 4. Sensitivity to the evidence threshold (AMI)

| Threshold | Flag P | Flag R | Review load | Unflagged P |
| --- | --- | --- | --- | --- |
| 60 | 0.868 | 0.653 | 0.587 | 0.288 |
| 70 | 0.879 | 0.735 | 0.658 | 0.326 |
| 80 | 0.864 | 0.814 | 0.739 | 0.349 |
| **85 (default)** | 0.858 | 0.830 | 0.759 | 0.344 |
| 90 | 0.851 | 0.862 | 0.794 | 0.376 |
| 95 | 0.841 | 0.901 | 0.843 | 0.441 |

(The full table, with 65 and 75 and standard deviations, is in paper_tables.)

**Draft text.**

Flag precision barely moves across the range (0.84–0.88). Raising the threshold mainly trades
review load for recall: from 60 to 95, recall rises from 0.65 to 0.90 and review load from 0.59 to
0.84.

The threshold changes only the quote check. Action items stay flagged by the completeness rule
at every threshold (§3), so the sweep mainly moves decisions in and out of review.

No threshold gives both a low review load and a high recall. On AMI, the threshold is a dial for
how cautious to be, not a point where quality peaks. The default of 85 sits in the middle of the
curve. A deployment that values a short review queue can lower it to 70–75 and lose about 10
points of recall.

## 5. End-to-end on recognised speech (AMI audio, 20 meetings × 3 runs)

| Metric | Baseline A | Full system |
| --- | --- | --- |
| Word error rate | 0.216 ± 0.051 | |
| Decision F1 | 0.170 ± 0.254 | 0.170 ± 0.254 |
| Action F1 | 0.192 ± 0.291 | 0.192 ± 0.291 |
| Owner accuracy | 0.225 ± 0.380 | 0.225 ± 0.380 |
| Date accuracy | 0.950 ± 0.224 | **1.000 ± 0.000** |
| Flag precision | – | 0.886 ± 0.218 |
| Flag recall | 0.000 | 0.789 ± 0.231 |
| Review load | 0.000 | 0.751 ± 0.225 |
| Unflagged precision | 0.146 ± 0.179 | 0.229 ± 0.343 |
| Failed runs | 0 | 0 |

**Draft text.**

From the recordings, at a word error rate of 0.216, the pattern of §2 holds:
- **Dates:** date accuracy rises from 0.950 to 1.000, so every invented due date is removed. The
  model invented fewer dates on recognised speech than on the reference transcripts.
- **Unchecked items:** unflagged precision rises from 0.146 to 0.229, a factor of about 1.6 (1.8
  on the reference transcripts).
- **Extraction:** decision F1 falls from 0.227 to 0.170 compared with the reference transcripts.
  Action F1 is about the same (0.192 against 0.204).

**The flags are a little better than chance.** Item error is about 0.85 (baseline precision
0.146). At a review load of 0.751, random flagging would give a flag precision of about 0.85 and a
flag recall of about 0.75. The full system reaches 0.886 and 0.789, 3 to 4 points above both,
which is close to the margin on the reference transcripts (5 and 7 points).

**The threshold sweep** (paper_tables) shows the same trade-off as §4. On recognised speech, the
lower thresholds do slightly better: at 60, flag precision is 0.931 and unflagged precision 0.266,
at a review load of 0.571. Above 85, unflagged precision becomes unstable, because only a handful
of items per meeting go unflagged.

**Owner accuracy (0.225) is a lower bound**, for two reasons:
- **Anonymous speaker labels:** speaker detection labels voices "Speaker 1" to "Speaker 4" and
  doesn't know the AMI roles, while the reference owners are role names. In the product, users
  rename speakers (STT-04), which this run doesn't simulate.
- **Labels not parsed:** the evaluation's transcript parser doesn't treat "Speaker 1:" as a
  speaker label, so the model saw the label as part of the text. This is a limitation of the
  harness.

**Run-to-run variance.** Single runs of this condition differ a lot: one earlier single run gave a
flag precision of 0.909 and an unflagged precision of 0.160. Per-meeting results vary between runs
of the same transcript, which is why every result in this paper is averaged over 3 runs.

## 6. Speech recognition

**Draft text.**

"On the AMI headset mix, faster-whisper `large-v3-turbo` (int8_float16) with voice-activity
filtering reaches a word error rate of 0.216 ± 0.051 over the 20 test meetings. WER is computed
on the spoken words only, after lowercasing, removing punctuation and removing filled pauses (um,
uh, mm-hmm), which the AMI transcripts record and the recogniser usually leaves out."

This is in the range usually reported for Whisper large-class models on this data, roughly the
mid-teens to mid-twenties; the exact figure depends on the normalisation.

Note for the record: an earlier figure of 0.660 came from a scoring error and must not be used.
Timestamps and speaker labels were counted as words. The scorer now strips them
(`evaluation.scoring.spoken_text`, with a test).

## 7. Systems (RTX 3070 Laptop GPU, 8 GB; 3 runs per recording)

| Audio | Transcribe | Diarize | Analyse | Total* | RTF ASR | RTF speech | Peak GPU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10.7 min | 16.6 ± 0.1 s | 22.5 ± 0.4 s | 25.2 ± 0.4 s (1 call) | 64.5 s | 0.026 | 0.061 | 5,707 MiB |
| 30.3 min | 35.2 ± 0.7 s | 65.2 ± 0.5 s | 28.5 ± 1.1 s (1 call) | 129.3 s | 0.019 | 0.056 | 5,707 MiB |
| 60.1 min | 111.1 ± 0.1 s | 130.1 ± 1.1 s | 77.7 ± 4.5 s (4 calls) | 319.5 s | 0.031 | 0.067 | 5,708 MiB |

\*Sum of the stage means, including decoding (under 1 s). The cold start (loading the models) of
6.2–7.5 s is reported separately. The idle GPU used 64 MiB. Each run started with an empty GPU:
the LLM unloaded and the worker restarted.

**Draft text.**

On a consumer laptop GPU with 8 GB, a 60-minute meeting becomes evidence-checked notes in about
5.3 minutes, 1/11 of real time. Speech recognition runs at 0.02–0.03 of real time and speaker
detection at about 0.035. Speech recognition plus speaker detection stay below 0.07 of real time
at every length.

Analysis time grows with the number of LLM calls. Meetings up to 30 minutes fit in one call of the
16k-token context; the 60-minute meeting needed four (AI-08 chunking). Peak GPU memory was the
same at every length, 5.7 GB, because the stages run one after another and each frees the GPU for
the next.

Run-to-run variation was about 2% or less for the speech stages and below 6% for analysis.

**Limitations to state.**
- **Speaker detection on 8 GB:** pyannote's clustering step first tries a GPU allocation of about
  10 GB. That fails on an 8 GB card, and the library falls back to a slower path; diarization
  stays on the GPU and the run completes.
- **Laptop conditions:** an earlier session on the same laptop, likely under thermal or power
  limits, ran up to 3× slower and had LLM timeouts. Report these numbers as measured on AC power
  in performance mode.

## 8. Air-gapped operation

| Measure | Value |
| --- | --- |
| Packets captured on the MeetWise network | 61,774 |
| Packets with an internet endpoint | 0 |
| Ollama connections to internet addresses | 0 |

**Draft text.**

We captured packet headers on the MeetWise Docker network during the full systems benchmark (nine
runs) and one further analysis run, while sampling the host's Ollama connections. With
`AIRGAPPED=true`, none of the 61,774 packets had an internet endpoint, and Ollama opened no
internet connections.

**The configuration flag alone was not enough.** The first capture, on the previous version, found
303 outbound packets during the same workload:
- **onnxruntime telemetry:** onnxruntime 1.32, which runs Whisper's voice-activity filter, sends
  telemetry to Microsoft (`mobile.events.data.microsoft.com`).
- **Model update check:** loading the speech model asked the Hugging Face Hub for the latest model
  revision, although the model was cached.

The traffic held no meeting content. The capture recorded headers only, and both events come from
library start-up, not from processing. Still, it broke the zero-egress claim.

Both were fixed:
- the telemetry is switched off before the library loads;
- the speech model loads from the local cache only in air-gapped mode.

The second capture is the one reported above.

The lesson for privacy-preserving systems is that third-party ML libraries can open network
connections on their own. Verifying at the network level, not by configuration review, is what
revealed them.

## 9. Error analysis

Counts from the human judgements of run 1 (reference transcripts / recognised speech).

1. **Unfaithful items are common at 7B, especially action items.**
   - *Action items:* 31 of 58 (53%) and 30 of 50 (60%) are unfaithful.
   - *Decisions:* 28 of 77 (36%) and 28 of 76 (37%).

   Recognition errors at a WER of 0.216 add little: the unfaithful share of decisions is almost
   the same on both inputs. The language model, not the recogniser, is the main source of
   unfaithful notes.
2. **Invented due dates:** about 16% of AMI action items (about 5% on recognised speech) carried a
   due date the meeting never mentioned. The evidence-bound date resolver removed every one.
3. **Missed unfaithful items are all decisions:** 9 (reference transcripts) and 12 (recognised
   speech) unfaithful decisions passed the quote check without a flag. No unfaithful action item
   went unflagged, because the completeness rule flagged them all.
4. **Why the quote check misses unfaithful decisions.** The authors read all 21 unfaithful
   decisions that passed unflagged and classified them by the relation between quote and claim:

   | Error | Reference | Speech | Total |
   | --- | --- | --- | --- |
   | Suggestion or tentative idea recorded as a decision | 7 | 6 | 13 |
   | Claim adds detail the quote doesn't contain, or distorts it | 0 | 5 | 5 |
   | Real quote, unrelated to the claim | 2 | 0 | 2 |
   | Garbled recognised quote | 0 | 1 | 1 |

   The main error is **over-claiming**: 13 of 21. A participant proposes something ("we should show
   the prototype to different age groups", "I wonder if a small display would help", "you could
   make a simple and a deluxe model"), nobody agrees, and the model records it as a decision.

   **Embellishment** appeared only on recognised speech (5 of 12 there). For example, a remark that
   software updates are cheapest at the service centre became "parental controls via service
   centres".

   **Unrelated quotes** also pass: a decision to use a standard battery was backed by a real
   sentence about rubber buttons. The check confirms that the quote exists, not that it is about
   the claim.

   All four errors are invisible to a verbatim match, because every quote is real. Two checks would
   target them:
   - a check that the quote expresses agreement, not a proposal (the gold format already separates
     `not_decisions`);
   - an entailment check between quote and claim.
5. **The cost of the completeness rule:** all 47 faithful action items (27 + 20) were sent for
   review alongside the unfaithful ones. In meetings that do name owners and dates, this rule would
   flag less; AMI is a worst case for it.
6. **Reference mismatch:** against AMI's summaries, about 81% of items count as wrong, but people
   found only 44% unfaithful. The difference is true content that the summaries leave out (§3).
7. **Speaker identity on recognised speech:** owners can't be resolved to names or roles without a
   naming step (§5).

## 10. Threats to validity

- **Small action set:** AMI has only 30 actions, 15 with owners, so owner accuracy rests on few
  items. `--full-ami` (140 meetings) gives more.
- **One model:** one quantised 7B model was tested. Results may differ for larger models.
- **One machine:** all timings come from a single laptop GPU.
- **Pilot own data:** the one own meeting (a scripted role-play, text only) served as a pilot
  and is not reported as a result. All reported results use the public AMI test split.
- **Annotators are authors:** both annotators (N.R.T. and A.B.) are authors of the paper, a possible source of bias.
  The judging was blind to the system's output.
- **Small agreement sample:** agreement was measured on 52 items.
- **Possible version mismatch:** the comparison runs (§2 and §4) were produced on `develop` before
  the release tag. The analysis code they used is identical to the release apart from the
  egress and table fixes; rerun on the tag if the venue requires it.
