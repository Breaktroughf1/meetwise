#!/usr/bin/env bash
# Air-gap evidence (EVAL): capture every packet on the MeetWise Docker network while you process
# a meeting, then report any packet with an internet (public) endpoint. Also samples the host's
# Ollama process for connections to public addresses. Expect "RESULT: no outbound traffic".
#
#   sudo scripts/airgap_capture.sh            # stop with Ctrl-C after the meeting is processed
#   sudo scripts/airgap_capture.sh 900        # or stop after 900 seconds
#   sudo AIRGAP_OUT=eval/paper/airgap scripts/airgap_capture.sh --until FILE   # stop when FILE exists
#
# Needs: tcpdump and ss (iproute2) on the host, Docker, the stack running (./meetwise up) with
# AIRGAPPED=true. Headers only (snap length 96 bytes): the capture never holds meeting content.
# Output: airgap-<timestamp>/ with capture.pcap, capture.txt, ollama-ss.txt and report.txt.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v tcpdump >/dev/null || { echo "Install tcpdump first (e.g. sudo apt-get install -y tcpdump)." >&2; exit 1; }
command -v ss >/dev/null || { echo "Install iproute2 (ss) first." >&2; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Run with sudo: capturing packets needs root." >&2; exit 1; }
# One capture at a time: two tcpdumps writing the same file would corrupt the evidence.
# (Checked by the tcpdump process: sudo's own processes also carry this script's name.)
if pgrep -f "tcpdump .*-s 96 -nn -U -w " >/dev/null; then
  echo "Another air-gap capture is already running. Stop it first:" >&2
  echo "  sudo pkill -INT -f airgap_capture.sh" >&2
  exit 1
fi

net_id=$(docker network inspect -f '{{.Id}}' meetwise_default 2>/dev/null) \
  || { echo "The MeetWise network is not up: run ./meetwise up first." >&2; exit 1; }
iface=$(docker network inspect -f '{{index .Options "com.docker.network.bridge.name"}}' meetwise_default)
[ -n "$iface" ] || iface="br-${net_id:0:12}"
ip link show "$iface" >/dev/null 2>&1 || { echo "Bridge $iface not found." >&2; exit 1; }

out="${AIRGAP_OUT:-airgap-$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$out"
echo "Capturing on $iface (all MeetWise containers) into $out/ ..."
echo "Now process a meeting in MeetWise (upload a recording and wait until the notes are ready)."
# tcpdump writes into a pipe this script owns. Debian's AppArmor profile for tcpdump refuses
# signals from other processes, root included, so tcpdump is never killed: closing the pipe makes
# its next write fail and it exits by itself.
tcpdump -i "$iface" -s 96 -nn -U -w - 2>"$out/tcpdump.log" | cat >"$out/capture.pcap" &
writer_pid=$!
sleep 1
tcpdump_pid=$(pgrep -n -f "tcpdump -i $iface -s 96 -nn -U -w -" || true)
alive() { [ -n "${1:-}" ] && [ -d "/proc/$1" ]; }
(
  while alive "$tcpdump_pid"; do
    ss -tnpH state established 2>/dev/null | grep -i ollama || true
    sleep 2
  done
) >"$out/ollama-ss.txt" &
sampler_pid=$!

nudge() {  # one packet across the bridge, so tcpdump makes its next (failing) write
  local ip
  ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' meetwise-db-1 2>/dev/null || true)
  [ -n "$ip" ] && ping -c 2 -W 1 "$ip" >/dev/null 2>&1 || true
}
stop() {
  kill "$writer_pid" 2>/dev/null || true
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    alive "$tcpdump_pid" || break
    nudge
    sleep 1
  done
  alive "$tcpdump_pid" && echo "Note: tcpdump (pid $tcpdump_pid) did not exit; it stops at its next packet." >&2
  wait "$sampler_pid" 2>/dev/null || true
}
trap 'stop; trap - INT TERM' INT TERM
if [ "${1:-}" = "--until" ]; then
  [ -n "${2:-}" ] || { echo "usage: --until FILE" >&2; stop; exit 2; }
  while [ ! -e "$2" ] && alive "$tcpdump_pid"; do sleep 1; done
  stop
elif [ -n "${1:-}" ]; then sleep "$1"; stop
else
  while alive "$tcpdump_pid"; do sleep 1; done
  stop
fi

if ! tcpdump -nn -q -r "$out/capture.pcap" >"$out/capture.txt" 2>"$out/read.log"; then
  echo "Could not read the capture (see $out/read.log)." >&2
fi
# Which container has which address, so the report's local addresses can be named.
docker ps --format '{{.Names}}' 2>/dev/null | while read -r name; do
  printf '%s %s\n' "$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' "$name")" "$name"
done >"$out/containers.txt" 2>/dev/null || true
status=0
python3 scripts/airgap_report.py "$out/capture.txt" "$out/ollama-ss.txt" | tee "$out/report.txt" || status=$?
echo "Saved in $out/ (share capture.pcap and report.txt as the paper's evidence)."
exit "$status"
