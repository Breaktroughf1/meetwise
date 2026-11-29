#!/usr/bin/env bash
# MeetWise paper: prepare, run and record everything a script can do for the paper, in one go.
#
#   scripts/paper.sh                      # default: AMI test split (20 meetings), 3 runs each
#   scripts/paper.sh --check              # only check that this machine is ready
#   scripts/paper.sh --full-ami           # all 140 AMI meetings (about 14 hours more)
#   scripts/paper.sh --zip ~/Downloads/ami_public_manual_1.6.2.zip --runs 3 --no-audio
#   scripts/paper.sh --from 5             # resume: keep finished runs, start at step 5 (or 6, 7)
#   scripts/paper.sh --only 5             # redo one step (4, 5 or 6), keep the others, rebuild tables
#   scripts/paper.sh --only 5 --asr-runs 3   # speech step with 3 runs per meeting (default 1)
#
# What it does:
#   1. Checks Docker, the NVIDIA GPU, tcpdump, sudo, AIRGAPPED=true, Ollama and its two models,
#      disk space, and the AMI annotations zip (found in ~/Downloads).
#   2. Starts MeetWise with the GPU and speaker detection; makes sure the models are downloaded.
#   3. Imports the AMI test split; downloads its audio (WER) and three AMI meetings of about 10, 30
#      and 60 minutes (systems table). The internet is needed only up to here.
#   4. Baseline A vs full system, with the evidence-threshold sweep 60-95, on AMI reference
#      transcripts and on the own gold set (eval/gold), --runs times each.
#   5. Speech recognition end to end on the AMI audio: WER, plus the comparison on ASR transcripts.
#   6. Under packet capture: the systems benchmark (every recording in eval/bench, --runs times)
#      and an analysis run; the capture report says whether anything left the machine.
#   7. Writes eval/paper/paper_tables.md and paper_tables.tex, and prints what people must do next
#      (human faithfulness judgements, the second annotator, one run with the network unplugged).
#
# Everything is logged to eval/paper/paper-run-<time>.log. The script never prints meeting text.
# Data: AMI Meeting Corpus, CC BY 4.0 (cite Carletta et al. 2005).
set -euo pipefail
cd "$(dirname "$0")/.."

RUNS=3 SPLIT="test" AUDIO=1 CHECK_ONLY=0 ZIP_SRC="" FROM=1 TO=7 ASR_RUNS=1
while [ $# -gt 0 ]; do
  case "$1" in
    --runs) RUNS=$2; shift ;;
    --zip) ZIP_SRC=$2; shift ;;
    --full-ami) SPLIT="all" ;;
    --no-audio) AUDIO=0 ;;
    --check) CHECK_ONLY=1 ;;
    --from) FROM=$2; shift ;;
    --only) FROM=$2; TO=$2; shift ;;
    --asr-runs) ASR_RUNS=$2; shift ;;
    -h|--help) sed -n '2,28p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done

MODEL=qwen2.5:7b-instruct-q4_K_M
EMBED=nomic-embed-text
OLLAMA=${OLLAMA_URL:-http://localhost:11434}
ZIP=eval/ami_public_manual_1.6.2.zip
OUT=eval/runs-paper
PAPER=eval/paper
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$OUT" "$PAPER" eval/bench eval/ami-audio
LOG="$PAPER/paper-run-$STAMP.log"
exec > >(tee -a "$LOG") 2>&1

step() { echo; echo "== [$(date +%H:%M:%S)] $*"; }
fail() { echo "STOP: $*" >&2; exit 1; }
latest() { find "$1" -mindepth 1 -maxdepth 1 -type d | sort | tail -1; }
download() {  # url file: resumable, patient with a busy server; skips files already complete
  [ -s "$2" ] && return 0
  local attempt
  for attempt in 1 2 3 4 5 6 7 8; do
    if curl -fL -sS -C - -A "meetwise-eval/1.0" -o "$2.part" "$1"; then
      mv "$2.part" "$2"
      sleep 2  # be gentle with the AMI mirror between files
      return 0
    fi
    echo "  server refused or busy (attempt $attempt of 8); waiting $((attempt * 20)) s"
    sleep $((attempt * 20))
  done
  echo "  WARNING: could not download $(basename "$2"); continuing without it"
  return 1
}
has_model() { curl -fsS "$OLLAMA/api/tags" | grep -q "\"name\":\"$1"; }
# Ask Ollama to drop the LLM from the GPU now (it reloads on the next request): on an 8 GB GPU the
# speech models and a 7B LLM do not fit together.
unload_llm() { curl -fsS "$OLLAMA/api/generate" -d "{\"model\":\"$MODEL\",\"keep_alive\":0}" >/dev/null || true; }
run_dir() { [ -d "$1" ] && latest "$1"; }
# A fresh worker with the GPU visible. Restarting also restores GPU access when the host's systemd
# reloaded and the container lost it ("Failed to initialize NVML"), a known NVIDIA toolkit issue.
fresh_worker() {
  docker restart meetwise-worker-1 >/dev/null
  for _ in $(seq 1 60); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' meetwise-worker-1 2>/dev/null)" = healthy ] && break
    sleep 2
  done
  docker exec meetwise-worker-1 nvidia-smi -L >/dev/null 2>&1
}

# ---------------------------------------------------------------------------------------------
step "1/7 Checks"
[ "$(id -u)" != 0 ] || fail "run as your normal user (the script asks for sudo when it needs it)"
command -v docker >/dev/null || fail "Docker is not installed"
command -v curl >/dev/null || fail "curl is not installed"
if command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1; then
  echo "GPU: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | head -1)"
else
  fail "no NVIDIA GPU visible (nvidia-smi); the paper's systems numbers need the GPU"
fi
grep -qE '^AIRGAPPED=true' backend/.env 2>/dev/null || fail "set AIRGAPPED=true in backend/.env"
if ! command -v tcpdump >/dev/null; then
  echo "Installing tcpdump (packet capture for the air-gap evidence)..."
  sudo apt-get install -y tcpdump
fi
command -v ss >/dev/null || fail "ss (iproute2) is missing"
echo "sudo is needed for the packet capture:"
sudo -v
( while kill -0 $$ 2>/dev/null; do sudo -n true; sleep 50; done ) 2>/dev/null &

curl -fsS "$OLLAMA/api/tags" >/dev/null || fail "Ollama is not answering at $OLLAMA (start it: ollama serve)"
for m in "$MODEL" "$EMBED"; do
  if ! has_model "$m"; then
    echo "Pulling $m into Ollama..."
    if command -v ollama >/dev/null; then ollama pull "$m"
    else curl -fsS "$OLLAMA/api/pull" -d "{\"name\":\"$m\"}" >/dev/null; fi
    has_model "$m" || fail "could not pull $m"
  fi
done
echo "Ollama: $MODEL and $EMBED present"

if [ -z "$ZIP_SRC" ]; then
  for c in "$HOME/Downloads/ami_public_manual_1.6.2.zip" "$HOME"/Downloads/ami_public_manual*.zip; do
    [ -s "$c" ] && { ZIP_SRC=$c; break; }
  done
fi
if [ -n "$ZIP_SRC" ]; then
  [ -s "$ZIP_SRC" ] || fail "AMI zip not found: $ZIP_SRC"
  cp -u "$ZIP_SRC" "$ZIP"
  echo "AMI annotations: $ZIP_SRC"
elif [ ! -s "$ZIP" ]; then
  echo "AMI zip not in ~/Downloads; downloading it..."
  download https://groups.inf.ed.ac.uk/ami/AMICorpusAnnotations/ami_public_manual_1.6.2.zip "$ZIP"
fi

free_gb=$(df -Pk . | awk 'NR==2 {print int($4/1048576)}')
need_gb=$([ "$AUDIO" = 1 ] && echo 4 || echo 2)
[ "$free_gb" -ge "$need_gb" ] || fail "need about ${need_gb} GB free disk, have ${free_gb} GB"
echo "Disk: ${free_gb} GB free"
own=$(find eval/gold -mindepth 1 -maxdepth 1 -type d | wc -l)
echo "Own gold set: $own meetings in eval/gold (the paper needs at least 12)"
if [ "$CHECK_ONLY" = 1 ]; then echo; echo "Ready."; exit 0; fi

# ---------------------------------------------------------------------------------------------
step "2/7 Start MeetWise (GPU, speaker detection) and the local models"
./meetwise up --gpu --diarize
./meetwise fetch-models

# ---------------------------------------------------------------------------------------------
step "3/7 AMI data (last step that uses the internet)"
./meetwise eval ami "/$ZIP" --split "$SPLIT" --out /eval/gold-ami
if [ "$AUDIO" = 1 ]; then
  ids=$(find eval/gold-ami -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort)
  n=$(echo "$ids" | wc -w); i=0; have=()
  for id in $ids; do
    i=$((i + 1)); echo "audio $i/$n: $id"
    if download "$(./meetwise eval ami_audio url "$id")" "eval/ami-audio/$id.Mix-Headset.wav"; then
      have+=("$id")
    fi
  done
  echo "AMI audio: ${#have[@]} of $n meetings"
  if [ ${#have[@]} -gt 0 ]; then
    # Only meetings whose audio arrived, so the WER run never mixes in reference transcripts.
    ./meetwise eval ami "/$ZIP" --meetings "$(IFS=,; echo "${have[*]}")" \
      --out /eval/gold-ami-asr --audio-dir /eval/ami-audio
  fi
  for id in $(./meetwise eval ami_audio picks "/$ZIP" --minutes 10,30,60); do
    echo "benchmark recording: $id"
    download "$(./meetwise eval ami_audio url "$id")" "eval/bench/AMI-$id.wav" || true
  done
fi

# ---------------------------------------------------------------------------------------------
want() { [ "$FROM" -le "$1" ] && [ "$1" -le "$TO" ]; }  # step $1 runs this time
if want 4; then
  step "4/7 Baseline A vs full system, threshold sweep ($RUNS runs per meeting)"
  docker restart meetwise-worker-1 >/dev/null  # free the worker's GPU memory for the runs
  ./meetwise eval run --runs "$RUNS" --gold /eval/gold-ami --out "/$OUT/ami"
  unload_llm
  ./meetwise eval run --runs "$RUNS" --stt --out "/$OUT/own"
else
  step "4/7 Comparison: kept from the earlier run ($(run_dir "$OUT/ami" || echo none))"
fi

if want 5 && [ "$AUDIO" = 1 ] && [ -d eval/gold-ami-asr ]; then
  step "5/7 Speech recognition end to end on AMI audio (WER)"
  docker restart meetwise-worker-1 >/dev/null
  unload_llm
  ./meetwise eval run --runs "$ASR_RUNS" --stt --gold /eval/gold-ami-asr --out "/$OUT/ami-asr"
elif want 5; then
  step "5/7 Speech recognition on AMI audio: skipped (--no-audio, or no audio downloaded)"
else
  step "5/7 Speech recognition: kept from the earlier run"
fi

# ---------------------------------------------------------------------------------------------
capture_status=0
if want 6; then
  step "6/7 Systems benchmark under packet capture"
  docker restart meetwise-worker-1 >/dev/null
  unload_llm
  sleep 10
  if pgrep -f "airgap_capture.sh" >/dev/null || pgrep -f "tcpdump .*-s 96 -nn -U -w " >/dev/null; then
    echo "-- stopping captures left over from an earlier run"
    touch "$PWD/$PAPER/.capture-stop"; sleep 3
    sudo pkill -INT -f "airgap_capture.sh" || true
    sleep 3
    if pgrep -f "tcpdump .*-s 96 -nn -U -w " >/dev/null; then
      # AppArmor's tcpdump profile refuses signals, even from root.
      echo "An old tcpdump is still running and cannot be signalled (AppArmor). Clear it with:" >&2
      echo "  sudo apparmor_parser -R /etc/apparmor.d/usr.bin.tcpdump && sudo pkill tcpdump" >&2
      echo "  sudo apparmor_parser -a /etc/apparmor.d/usr.bin.tcpdump" >&2
      echo "or reboot, then run: scripts/paper.sh --from 6" >&2
      exit 1
    fi
  fi
  sudo rm -rf "$PWD/$PAPER/airgap"  # a fresh capture folder, never a mix of runs
  stopfile="$PWD/$PAPER/.capture-stop"; rm -f "$stopfile"
  report="$PWD/$PAPER/airgap/report.txt"; sudo rm -f "$report"
  # sudo -b backgrounds the capture itself: a plain `sudo ... &` can be stopped by the terminal
  # (SIGTTOU) when it exits, and the script would wait for it forever.
  # shellcheck disable=SC2024  # the log is meant to be written by you, not root
  sudo -b AIRGAP_OUT="$PWD/$PAPER/airgap" scripts/airgap_capture.sh --until "$stopfile" \
    >>"$PAPER/airgap-capture.log" 2>&1
  trap 'touch "$stopfile"' EXIT  # never leave the capture running if something fails
  sleep 5
  : >"$OUT/bench.txt"
  shopt -s nullglob
  recordings=(eval/bench/*.{m4a,mp3,wav,mp4,webm,mov,mkv})
  [ ${#recordings[@]} -gt 0 ] || echo "No recordings in eval/bench/: the systems table will be empty."
  for f in "${recordings[@]}"; do
    for r in $(seq 1 "$RUNS"); do
      echo "-- $(basename "$f") run $r"
      unload_llm
      if ! fresh_worker; then
        echo "   SKIPPED: the worker cannot see the GPU (see docker/README.md, GPU section)"
        continue
      fi
      ./meetwise bench "$f" | tee -a "$OUT/bench.txt" || echo "   (benchmark run failed; see above)"
    done
  done
  echo "-- analysis run (check-ai), at most 10 minutes"
  # --foreground and </dev/null: without them timeout runs check-ai in a background process
  # group, the terminal stops it as soon as docker touches the tty, and it sits silent until killed.
  timeout --foreground 600 ./meetwise check-ai </dev/null || echo "   (check-ai reported a problem or timed out; see above)"
  echo "-- stopping the packet capture"
  touch "$stopfile"
  for _ in $(seq 1 120); do [ -s "$report" ] && break; sleep 1; done
  if [ ! -s "$report" ]; then
    echo "   capture did not finish by itself; stopping it"
    sudo pkill -INT -f "airgap_capture.sh --until" || true
    for _ in $(seq 1 30); do [ -s "$report" ] && break; sleep 1; done
  fi
  grep -q "RESULT: no outbound traffic" "$report" 2>/dev/null || capture_status=1
  cat "$report" 2>/dev/null || echo "   no capture report (see $PAPER/airgap-capture.log)"
else
  step "6/7 Benchmark and capture: kept from the earlier run"
fi

# ---------------------------------------------------------------------------------------------
step "7/7 Tables"
cmd=(./meetwise eval tables)
for d in ami own ami-asr; do
  r=$(run_dir "$OUT/$d" || true)
  [ -n "$r" ] && cmd+=(--run "$d=/$r")
done
[ -s "$OUT/bench.txt" ] && cmd+=(--bench "/$OUT/bench.txt")
[ -s "$PAPER/airgap/report.txt" ] && cmd+=(--airgap "/$PAPER/airgap/report.txt")
cmd+=(--out "/$PAPER")
"${cmd[@]}" >/dev/null
printf '%q ' "${cmd[@]}" >"$PAPER/rebuild-tables.sh"; echo >>"$PAPER/rebuild-tables.sh"

cat <<EOF

Done. Results:
  Tables:         $PAPER/paper_tables.md and $PAPER/paper_tables.tex
  Runs:           $OUT/ (results.json, report.md, review.csv per run)
  Systems:        $OUT/bench.txt
  Air-gap:        $PAPER/airgap/report.txt ($(grep -h '^RESULT' "$PAPER/airgap/report.txt" 2>/dev/null || echo "no capture yet"); exit code $capture_status)
  Log:            $LOG

Still to do by people (the paper needs these; a script must not invent them):
  1. Annotators fill human_faithful (yes/no) and human_confirm in each run's review.csv:
$(for d in ami own ami-asr; do [ -d "$OUT/$d" ] && echo "       $(latest "$OUT/$d")/review.csv"; done)
  2. Own gold set: $own of at least 12 meetings. Record with consent, annotate, and have a second
     annotator write notes.annotator2.json for at least 4; then: ./meetwise eval agreement
  3. One run with the network cable unplugged (process a meeting; it must still finish).
  4. Rebuild the tables with the human judgements: bash $PAPER/rebuild-tables.sh
EOF
