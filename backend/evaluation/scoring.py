"""Scoring for the AI evaluation (docs/14 §4.1, §4.4). Pure functions, no I/O.

Matching (docs/14 §4.4): a pair is a candidate when its token overlap (Dice coefficient on
normalised, lightly stemmed content words) reaches MATCH_THRESHOLD, or when an embedding
similarity, if given, reaches SIM_THRESHOLD. Abstractive references ("The remote will be sold
for 25 Euro") rarely share words with an extraction ("Set the price at 25 euros"), so the
embedding route matters for corpora such as AMI. Then one-to-one greedy by score. docs/14 §4.4
asks a human to confirm candidate matches: run.py writes them to a review sheet; the automatic
numbers are the pre-review estimate.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

MATCH_THRESHOLD = 0.6
SIM_THRESHOLD = 0.80  # embedding cosine (docs/14 §4.4)
_STOP = set(
    "a an the to of for and or on in at by with from this that these those is are be will we i you "
    "he she they it our your their my can could should would do does did up as".split()
)


def normalise(text: str) -> str:
    """Lowercase, punctuation removed, whitespace collapsed (WER normalisation, docs/14 §4.1)."""
    return " ".join(re.sub(r"[^\w\s']", " ", text.lower()).replace("'", "").split())


def _stem(token: str) -> str:
    """Plural to singular only ("euros"/"euro", "studies"/"study"); paraphrases are left to the
    embedding route, so the overlap measure stays predictable."""
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def content_tokens(text: str) -> set[str]:
    return {_stem(t) for t in normalise(text).split() if t not in _STOP}


def overlap(a: str, b: str) -> float:
    """Dice coefficient of content-word sets: 2|A∩B| / (|A|+|B|)."""
    ta, tb = content_tokens(a), content_tokens(b)
    if not ta or not tb:
        return 0.0
    return 2 * len(ta & tb) / (len(ta) + len(tb))


# Filled pauses are dropped from both sides before WER, as Whisper's English normaliser does:
# corpora such as AMI transcribe every "um", most recognisers leave them out.
FILLERS = {"um", "uh", "hmm", "mm", "mhm", "mmhmm", "uhhuh", "er", "erm", "ah"}


def _wer_words(text: str) -> list[str]:
    return [w for w in normalise(text).replace("-", "").split() if w not in FILLERS]


_STAMP = re.compile(r"^\[?(?:\d{1,2}:)?\d{1,2}:\d{2}\]?\s+")
_LABEL = re.compile(r"^[A-Za-z][\w'-]*(?: [\w'-]+){0,2}:\s+")


def spoken_text(transcript: str) -> str:
    """The spoken words of a transcript: each line without its leading timestamp and speaker label
    ("[00:12] Project Manager:", "Speaker 1:", "SPEAKER_02:"). WER is scored on these only."""
    words = []
    for raw in transcript.splitlines():
        line = _STAMP.sub("", raw.strip())
        line = _LABEL.sub("", line, count=1)
        if line:
            words.append(line)
    return " ".join(words)


def word_error_rate(reference: str, hypothesis: str) -> float:
    """WER = (S + D + I) / N on normalised words without filled pauses (Levenshtein over words)."""
    ref, hyp = _wer_words(reference), _wer_words(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1] / len(ref)


@dataclass(frozen=True)
class Match:
    ref: int
    pred: int
    score: float


def match_items(
    refs: list[str],
    preds: list[str],
    threshold: float = MATCH_THRESHOLD,
    similarity: Callable[[str, str], float] | None = None,
    sim_threshold: float = SIM_THRESHOLD,
) -> list[Match]:
    """One-to-one matches, best scores first; each reference matches at most one prediction.
    `similarity` (e.g. embedding cosine) is a second route to a candidate match."""
    candidates = []
    for i, r in enumerate(refs):
        for j, p in enumerate(preds):
            dice = overlap(r, p)
            sim = similarity(r, p) if similarity else 0.0
            if dice >= threshold or sim >= sim_threshold:
                candidates.append(Match(i, j, max(dice, sim)))
    pairs = sorted(candidates, key=lambda m: -m.score)
    used_r: set[int] = set()
    used_p: set[int] = set()
    out = []
    for m in pairs:
        if m.ref not in used_r and m.pred not in used_p:
            out.append(m)
            used_r.add(m.ref)
            used_p.add(m.pred)
    return sorted(out, key=lambda m: m.ref)


@dataclass
class PRF:
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 1.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 1.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


def prf(n_ref: int, n_pred: int, matches: list[Match]) -> PRF:
    return PRF(tp=len(matches), fp=n_pred - len(matches), fn=n_ref - len(matches))


def _person(name: str | None) -> str | None:
    return normalise(name) or None if name else None


def owner_correct(ref_owner: str | None, pred_owner: str | None) -> bool:
    """Correct null counts (docs/14 §4.1). Names match if one is a token subset of the other
    ("Ravi" vs "Ravi Kumar")."""
    r, p = _person(ref_owner), _person(pred_owner)
    if r is None or p is None:
        return r is None and p is None
    rt, pt = set(r.split()), set(p.split())
    return rt <= pt or pt <= rt


def date_correct(
    ref_date: date | None, ref_text: str | None, pred_date: date | None, pred_text: str | None
) -> bool:
    """ISO date equal, or correctly null (and the original words kept when there were any)."""
    if ref_date is not None:
        return pred_date == ref_date
    if pred_date is not None:
        return False
    return not ref_text or bool(pred_text and pred_text.strip())


@dataclass
class MeetingScore:
    meeting: str
    actions: PRF
    decisions: PRF
    owner_accuracy: float | None
    date_accuracy: float | None
    suggestions_as_decisions: int
    unsupported_evidence: float  # automatic proxy for the faithfulness audit
    wer: float | None = None
    matches: dict[str, list[Match]] = field(default_factory=dict)
    flags: "FlagScore | None" = None
    wrong: list[bool] = field(default_factory=list)  # per predicted item, decisions first


@dataclass
class FlagScore:
    """How well "Needs review" flags pick out wrong items (EVAL). An item is wrong when it matches
    no gold item, or is an action item whose owner or due date is wrong."""

    flagged: int
    wrong: int
    flagged_wrong: int
    total: int

    @property
    def precision(self) -> float | None:
        return self.flagged_wrong / self.flagged if self.flagged else None

    @property
    def recall(self) -> float | None:
        return self.flagged_wrong / self.wrong if self.wrong else None

    @property
    def review_load(self) -> float | None:
        """Share of items a person has to check."""
        return self.flagged / self.total if self.total else None

    @property
    def unflagged_precision(self) -> float | None:
        """Share of the items shown without a flag that are right: what can be trusted as is."""
        unflagged = self.total - self.flagged
        return (unflagged - (self.wrong - self.flagged_wrong)) / unflagged if unflagged else None


def flag_score(flags: list[bool], wrong: list[bool]) -> FlagScore:
    if len(flags) != len(wrong):
        raise ValueError("one flag per predicted item")
    return FlagScore(
        flagged=sum(flags),
        wrong=sum(wrong),
        flagged_wrong=sum(f and w for f, w in zip(flags, wrong, strict=True)),
        total=len(flags),
    )


def score_meeting(
    meeting: str,
    reference: dict,
    predicted: dict,
    *,
    evidence_ok: list[bool],
    wer: float | None = None,
    flags: list[bool] | None = None,
    owners_annotated: bool = True,
    similarity: Callable[[str, str], float] | None = None,
    sim_threshold: float = SIM_THRESHOLD,
) -> MeetingScore:
    """reference: gold notes (eval/README.md); predicted: decisions/action_items as stored
    (decision_text, task_text, owner, due_date, due_date_text). evidence_ok: one flag per
    predicted decision and action item, from services/evidence.py. flags: the system's
    needs_review per predicted item (decisions first). owners_annotated=False (e.g. a public
    corpus without owners or dates) leaves owner and date accuracy out."""
    r_act, p_act = reference.get("action_items", []), predicted.get("action_items", [])
    r_dec, p_dec = reference.get("decisions", []), predicted.get("decisions", [])
    act = match_items(
        [r["task"] for r in r_act],
        [p["task_text"] for p in p_act],
        similarity=similarity,
        sim_threshold=sim_threshold,
    )
    dec = match_items(
        [r["decision"] for r in r_dec],
        [p["decision_text"] for p in p_dec],
        similarity=similarity,
        sim_threshold=sim_threshold,
    )

    owners = [owner_correct(r_act[m.ref].get("owner"), p_act[m.pred].get("owner")) for m in act]
    dates = [
        date_correct(
            _as_date(r_act[m.ref].get("due_date")),
            r_act[m.ref].get("due_date_text"),
            _as_date(p_act[m.pred].get("due_date")),
            p_act[m.pred].get("due_date_text"),
        )
        for m in act
    ]
    if not owners_annotated:
        owners, dates = [], []
    owner_ok = {m.pred: ok for m, ok in zip(act, owners, strict=False)}
    date_ok = {m.pred: ok for m, ok in zip(act, dates, strict=False)}
    matched_act = {m.pred for m in act}
    wrong = [j not in {m.pred for m in dec} for j in range(len(p_dec))] + [
        j not in matched_act or not owner_ok.get(j, True) or not date_ok.get(j, True)
        for j in range(len(p_act))
    ]
    matched_dec = {m.pred for m in dec}
    suggestions = reference.get("not_decisions", [])
    sugg = sum(
        1
        for j, p in enumerate(p_dec)
        if j not in matched_dec
        and any(overlap(s, p["decision_text"]) >= MATCH_THRESHOLD for s in suggestions)
    )
    return MeetingScore(
        meeting=meeting,
        actions=prf(len(r_act), len(p_act), act),
        decisions=prf(len(r_dec), len(p_dec), dec),
        owner_accuracy=sum(owners) / len(owners) if owners else None,
        date_accuracy=sum(dates) / len(dates) if dates else None,
        suggestions_as_decisions=sugg,
        unsupported_evidence=(evidence_ok.count(False) / len(evidence_ok)) if evidence_ok else 0.0,
        wer=wer,
        matches={"action_items": act, "decisions": dec},
        flags=flag_score(flags, wrong) if flags is not None else None,
        wrong=wrong,
    )


def _as_date(value) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value))
