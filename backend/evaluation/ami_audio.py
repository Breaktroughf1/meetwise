"""AMI audio for the paper (EVAL): pick meetings by length and give their download links.

    python -m evaluation.ami_audio picks ami_public_manual_1.6.2.zip --minutes 10,30,60
    python -m evaluation.ami_audio url ES2010a

AMI audio is CC BY 4.0, from the University of Edinburgh's AMI mirror. The headset mix
(`<id>.Mix-Headset.wav`) is one 16 kHz track of all participants: the systems benchmark uses
meetings close to 10, 30 and 60 minutes, and the speech-recognition run uses the test split.
"""

import argparse
import zipfile
from xml.etree import ElementTree as ET

MIRROR = "https://groups.inf.ed.ac.uk/ami/AMICorpusMirror/amicorpus"


def audio_url(meeting: str) -> str:
    return f"{MIRROR}/{meeting}/audio/{meeting}.Mix-Headset.wav"


def durations(meetings_xml: bytes) -> dict[str, float]:
    root = ET.fromstring(meetings_xml)  # noqa: S314 - trusted corpus file
    out = {}
    for m in root.iter("meeting"):
        obs, dur = m.get("observation"), m.get("duration")
        if obs and dur:
            try:
                out[obs] = float(dur)
            except ValueError:
                continue
    return out


def picks(meetings_xml: bytes, minutes: list[float]) -> list[str]:
    """For each target length, the meeting closest to it (no meeting picked twice)."""
    durs = durations(meetings_xml)
    chosen: list[str] = []
    for target in minutes:
        left = {k: v for k, v in durs.items() if k not in chosen}
        chosen.append(min(left, key=lambda k: (abs(left[k] - target * 60), k)))
    return chosen


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("picks")
    p.add_argument("zip")
    p.add_argument("--minutes", default="10,30,60")
    u = sub.add_parser("url")
    u.add_argument("meeting")
    a = ap.parse_args(argv)
    if a.cmd == "url":
        print(audio_url(a.meeting))
        return
    with zipfile.ZipFile(a.zip) as z:
        xml = z.read("corpusResources/meetings.xml")
    print(" ".join(picks(xml, [float(m) for m in a.minutes.split(",")])))


if __name__ == "__main__":
    main()
