"""EVAL air-gap evidence: scripts/airgap_report.py classifies captured packets."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "airgap_report", ROOT / "scripts" / "airgap_report.py"
)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)

LOCAL = [
    "10:00:00.1 IP 172.18.0.5.43210 > 172.18.0.7.5432: tcp 120",
    "10:00:00.2 IP 172.18.0.7.5432 > 172.18.0.5.43210: tcp 0",
    "10:00:00.3 IP 172.18.0.5.50000 > 172.17.0.1.11434: tcp 900",
    "10:00:00.4 IP6 fe80::1.546 > ff02::1:2.547: UDP, length 32",
    "10:00:00.5 ARP, Request who-has 172.18.0.1 tell 172.18.0.5, length 28",
]
OUT = [
    "10:00:01.0 IP 172.18.0.5.43211 > 140.82.112.3.443: tcp 517",
    "10:00:01.1 IP6 fd00::5.40000 > 2606:4700::1111.443: UDP, length 1200",
]


def test_local_traffic_is_clean() -> None:
    total, public = report.outbound(LOCAL)
    assert total == 4 and not public


def test_internet_endpoints_are_reported() -> None:
    total, public = report.outbound(LOCAL + OUT)
    assert total == 6
    assert public == {"140.82.112.3:443": 1, "2606:4700::1111:443": 1}


def test_ollama_connections() -> None:
    rows = [
        'ESTAB 0 0 127.0.0.1:11434 127.0.0.1:51000 users:(("ollama",pid=9,fd=3))',
        'ESTAB 0 0 192.168.1.5:40000 104.21.0.1:443 users:(("ollama",pid=9,fd=7))',
        'ESTAB 0 0 192.168.1.5:40001 142.250.0.1:443 users:(("firefox",pid=7,fd=9))',
        # `ss -tnpH state established` has no State column
        '0 0 [2001:db8::5]:40002 [2a00:1450::1]:443 users:(("ollama",pid=9,fd=8))',
        '0 0 172.17.0.1:11434 172.18.0.5:50000 users:(("ollama",pid=9,fd=4))',
    ]
    assert report.ollama_public(rows) == {"104.21.0.1:443": 1, "2a00:1450::1:443": 1}


def test_main_exit_code(tmp_path, capsys) -> None:
    clean, dirty, ss = tmp_path / "c.txt", tmp_path / "d.txt", tmp_path / "ss.txt"
    clean.write_text("\n".join(LOCAL))
    dirty.write_text("\n".join(LOCAL + OUT))
    ss.write_text("")
    assert report.main([str(clean), str(ss)]) == 0
    assert "RESULT: no outbound traffic" in capsys.readouterr().out
    assert report.main([str(dirty)]) == 1


def test_empty_capture_is_not_clean(tmp_path, capsys) -> None:
    empty = tmp_path / "e.txt"
    empty.write_text("")
    assert report.main([str(empty)]) == 2
    out = capsys.readouterr().out
    assert "no packets captured" in out
    assert "RESULT: no outbound traffic" not in out


def test_report_names_the_local_side_of_outbound_packets(tmp_path, capsys) -> None:
    dirty = tmp_path / "d.txt"
    dirty.write_text("\n".join(LOCAL + OUT))
    assert report.main([str(dirty)]) == 1
    out = capsys.readouterr().out
    assert "MeetWise addresses in those packets" in out
