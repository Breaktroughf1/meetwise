#!/usr/bin/env bash
# Run every automatic part of the paper's evaluation on this (GPU) machine, then build the tables.
#
#   scripts/paper_eval.sh                 # AMI test split (20 meetings) + own gold set, 3 runs each
#   scripts/paper_eval.sh --full-ami      # all 140 AMI meetings (much longer)
#   RUNS=1 scripts/paper_eval.sh          # quick trial
#
# Before: ./meetwise up --gpu --diarize with AIRGAPPED=true; Ollama running with
# qwen2.5:7b-instruct-q4_K_M; recordings for the systems table in eval/bench/ (about 10, 30 and
# 60 minutes, any audio or video format).
# After (people, not this script): annotators fill human_faithful in each run's review.csv, run
# ./meetwise airgap-capture during a full run, then rebuild the tables (the command is printed).
set -euo pipefail
cd "$(dirname "$0")/.."
RUNS=${RUNS:-3}
SPLIT="test"
[ "${1:-}" = "--full-ami" ] && SPLIT=all
ZIP=eval/ami_public_manual_1.6.2.zip
OUT=eval/runs-paper
mkdir -p "$OUT" eval/bench

latest() { find "$1" -mindepth 1 -maxdepth 1 -type d | sort | tail -1; }

echo "== 1/5 AMI annotations"
if [ ! -s "$ZIP" ]; then
  curl -fL --retry 3 -o "$ZIP" https://groups.inf.ed.ac.uk/ami/AMICorpusAnnotations/ami_public_manual_1.6.2.zip
fi
./meetwise eval ami "/$ZIP" --split "$SPLIT" --out /eval/gold-ami

echo "== 2/5 AMI: Baseline A vs full system, threshold sweep ($RUNS runs per meeting)"
./meetwise eval run --runs "$RUNS" --gold /eval/gold-ami --out "/$OUT/ami"

echo "== 3/5 Own gold set (with WER where meetings have audio)"
./meetwise eval run --runs "$RUNS" --stt --out "/$OUT/own"

echo "== 4/5 Systems benchmark ($RUNS runs per recording in eval/bench/)"
: >"$OUT/bench.txt"
shopt -s nullglob
recordings=(eval/bench/*.{m4a,mp3,wav,mp4,webm,mov,mkv})
[ ${#recordings[@]} -gt 0 ] || echo "No recordings in eval/bench/: skipping the systems table."
for f in "${recordings[@]}"; do
  for i in $(seq 1 "$RUNS"); do
    echo "-- $(basename "$f") run $i"
    ./meetwise bench "$f" | tee -a "$OUT/bench.txt"
  done
done

echo "== 5/5 Tables"
ami_run=$(latest "$OUT/ami"); own_run=$(latest "$OUT/own")
tables_cmd=(./meetwise eval tables --run "ami=/$ami_run" --run "own=/$own_run" --out /eval/paper)
[ -s "$OUT/bench.txt" ] && tables_cmd+=(--bench "/$OUT/bench.txt")
"${tables_cmd[@]}" >/dev/null
echo "Tables written to eval/paper/paper_tables.md and paper_tables.tex"
cat <<EOF

Next, done by people:
  1. Annotators fill human_faithful (yes/no) and human_confirm in:
       $ami_run/review.csv
       $own_run/review.csv
  2. Second annotator: notes.annotator2.json for at least 4 own meetings, then:
       ./meetwise eval agreement
  3. Air-gap evidence: ./meetwise airgap-capture while processing a meeting end to end.
  4. Rebuild the tables with the human judgements and the capture:
       ${tables_cmd[*]} --airgap /airgap-<time>/report.txt
     (copy the airgap-<time>/ folder into eval/ first so the container can read it:
      then pass --airgap /eval/airgap-<time>/report.txt)
EOF
