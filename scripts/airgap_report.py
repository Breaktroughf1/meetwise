"""Summarise an air-gap packet capture (EVAL; used by scripts/airgap_capture.sh).

    python3 scripts/airgap_report.py capture.pcap.txt [ollama-connections.txt]

Input: `tcpdump -nn -q -r capture.pcap` text output, and optionally the `ss -tnpH` samples taken
during the run for the host's Ollama process. Every packet with an endpoint outside loopback,
private, link-local or multicast space counts as outbound. Prints counts and endpoints only:
the capture holds packet headers, never meeting content. Exit code 1 if anything left the host,
2 if nothing was captured.
Standard library only.
"""

import ipaddress
import re
import sys
from collections import Counter
from pathlib import Path

# "12:00:00.1 IP 172.18.0.5.43210 > 140.82.112.3.443: tcp 0"
# "12:00:00.1 IP6 fd00::5.1234 > 2606:4700::1.443: UDP, length 32"
_LINE = re.compile(r"\bIP6? (?P<src>\S+) > (?P<dst>\S+):\s")
_ENDPOINT = re.compile(r"^(?P<addr>.+)\.(?P<port>\d+)$")


def split_endpoint(text: str) -> tuple[str, str | None]:
    """'172.18.0.5.443' -> ('172.18.0.5', '443'); an address without a port stays whole."""
    m = _ENDPOINT.match(text.rstrip(":"))
    if m:
        try:
            ipaddress.ip_address(m["addr"])
            return m["addr"], m["port"]
        except ValueError:
            pass
    return text.rstrip(":"), None


def is_public(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
        or ip.is_reserved
    )


def outbound(lines: list[str]) -> tuple[int, Counter]:
    """(packets read, Counter of 'address:port' for packets with a public endpoint)."""
    total, public, _local = scan(lines)
    return total, public


def scan(lines: list[str]) -> tuple[int, Counter, Counter]:
    """Like outbound(), plus the local (MeetWise) address on the other side of those packets,
    which names the container that talked to the internet."""
    total, public, local = 0, Counter(), Counter()
    for line in lines:
        m = _LINE.search(line)
        if not m:
            continue
        total += 1
        ends = [split_endpoint(t) for t in (m["src"], m["dst"])]
        pub = [(a, p) for a, p in ends if is_public(a)]
        for addr, port in pub:
            public[f"{addr}:{port}" if port else addr] += 1
        if pub:
            for addr, _ in ends:
                if not is_public(addr):
                    local[addr] += 1
    return total, public, local


def ollama_public(lines: list[str]) -> Counter:
    """Public peers in `ss -tnpH` rows that belong to an ollama process."""
    peers = Counter()
    for line in lines:
        if "ollama" not in line:
            continue
        # The peer is the last address before the process column; `ss ... state established`
        # leaves out the State column, so positions differ between ss invocations.
        addrs = [c for c in line.split() if ":" in c and not c.startswith("users:")]
        if len(addrs) >= 2:
            addr, _, port = addrs[-1].rpartition(":")
            addr = addr.strip("[]")
            if is_public(addr):
                peers[f"{addr}:{port}"] += 1
    return peers


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    total, public, local = scan(Path(argv[0]).read_text(errors="replace").splitlines())
    ollama = (
        ollama_public(Path(argv[1]).read_text(errors="replace").splitlines())
        if len(argv) > 1
        else Counter()
    )
    print(f"Packets on the MeetWise network: {total}")
    print(f"Packets with a public (internet) endpoint: {sum(public.values())}")
    for ep, n in public.most_common(20):
        print(f"  {ep}  ({n} packets)")
    if local:
        print("MeetWise addresses in those packets (see containers.txt for the names):")
        for addr, n in local.most_common(10):
            print(f"  {addr}  ({n} packets)")
    if len(argv) > 1:
        print(f"Ollama connections to public addresses: {sum(ollama.values())}")
        for ep, n in ollama.most_common(20):
            print(f"  {ep}  (seen {n} times)")
    if total == 0:  # an empty capture proves nothing
        print("RESULT: no packets captured; the capture did not work, run it again")
        return 2
    clean = not public and not ollama
    print("RESULT: no outbound traffic" if clean else "RESULT: outbound traffic found")
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
