"""EVAL: AMI importer on a tiny synthetic zip in the AMI layout (no corpus download)."""

import json
import zipfile

from evaluation import ami

MEETINGS = """<?xml version="1.0"?><nite:root xmlns:nite="http://nite.sourceforge.net/">
<meeting nite:id="m1" type="scenario" observation="ES9999a" dateOnly="04-02-05">
  <speaker nite:id="s1" nxt_agent="A" role="PM"/><speaker nite:id="s2" nxt_agent="B" role="ID"/>
</meeting>
<meeting nite:id="m2" type="non-scenario" observation="EN9999a" dateOnly="12-11-05">
  <speaker nite:id="s3" nxt_agent="A"/>
</meeting></nite:root>"""

SUMMARY = """<?xml version="1.0"?><nite:root xmlns:nite="http://nite.sourceforge.net/">
<abstract><sentence>They met.</sentence></abstract>
<actions><sentence>The project manager will email the slides.</sentence>
<sentence>The PM and ID will build a prototype.</sentence><sentence>*NA*</sentence></actions>
<decisions><sentence>The remote will cost 25 Euro.</sentence></decisions>
</nite:root>"""


def words(*items):
    body = ""
    for i, (t, x, punct) in enumerate(items):
        attr = ' punc="true"' if punct else ""
        body += f'<w nite:id="w{i}" starttime="{t}" endtime="{t}"{attr}>{x}</w>'
    head = '<?xml version="1.0"?><nite:root xmlns:nite="http://nite.sourceforge.net/">'
    return f"{head}{body}</nite:root>"


def make_zip(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("corpusResources/meetings.xml", MEETINGS)
        z.writestr("abstractive/ES9999a.abssumm.xml", SUMMARY)
        z.writestr(
            "words/ES9999a.A.words.xml",
            words(
                (1.0, "Okay", False), (1.2, ".", True), (1.4, "Price", False), (75.0, "Next", False)
            ),
        )
        z.writestr("words/ES9999a.B.words.xml", words((3.0, "Agreed", False)))
        z.writestr(
            "abstractive/EN9999a.abssumm.xml", "<nite:root xmlns:nite='x'><actions/></nite:root>"
        )


def test_owner_of_roles_groups_and_shared() -> None:
    assert ami.owner_of("The project manager will email the slides.") == "Project Manager"
    assert ami.owner_of("Marketing will research trends.") == "Marketing Expert"
    assert ami.owner_of("The PM and ID will build a prototype.") is None
    assert ami.owner_of("The team will meet again.") is None
    assert ami.owner_of("Mentioned items will be added.") is None


def test_import_writes_gold_folders(tmp_path) -> None:
    make_zip(tmp_path / "ami.zip")
    done = ami.run(tmp_path / "ami.zip", tmp_path / "gold", None, None, None)
    assert [d["id"] for d in done] == ["ES9999a"]  # EN9999a has no decisions or actions
    g = tmp_path / "gold" / "ES9999a"
    lines = (g / "transcript.txt").read_text().splitlines()
    assert lines == [
        "[00:01] Project Manager: Okay. Price",
        "[00:03] Industrial Designer: Agreed",
        "[01:15] Project Manager: Next",
    ]
    notes = json.loads((g / "notes.json").read_text())
    assert [a["owner"] for a in notes["action_items"]] == ["Project Manager", None]  # *NA* dropped
    assert all(a["due_date"] is None for a in notes["action_items"])
    assert notes["decisions"][0]["decision"] == "The remote will cost 25 Euro."
    meta = json.loads((g / "meta.json").read_text())
    assert meta["meeting_date"] == "2005-02-04" and meta["owners_annotated"] is True
    assert meta["participants"] == ["Industrial Designer", "Project Manager"]
    assert "CC BY 4.0" in meta["source"]


def test_transcript_parses_for_the_pipeline(tmp_path) -> None:
    from app.services.transcript_text import parse_transcript_text

    make_zip(tmp_path / "ami.zip")
    ami.run(tmp_path / "ami.zip", tmp_path / "gold", ["ES9999a"], None, None)
    segs = parse_transcript_text((tmp_path / "gold" / "ES9999a" / "transcript.txt").read_text())
    assert [(s.start_ms, s.speaker) for s in segs] == [
        (1000, "Project Manager"),
        (3000, "Industrial Designer"),
        (75000, "Project Manager"),
    ]


def test_audio_picks_and_urls() -> None:
    from evaluation import ami_audio

    xml = b"""<nite:root xmlns:nite="http://nite.sourceforge.net/">
    <meeting observation="A" duration="650.5"/><meeting observation="B" duration="1806"/>
    <meeting observation="C" duration="3614.2"/><meeting observation="D" duration="900"/>
    <meeting observation="E" duration="bad"/></nite:root>"""
    assert ami_audio.picks(xml, [10, 30, 60]) == ["A", "B", "C"]
    assert ami_audio.picks(xml, [10, 10]) == ["A", "D"]  # never the same meeting twice
    assert ami_audio.audio_url("ES2010a").endswith("/ES2010a/audio/ES2010a.Mix-Headset.wav")


def test_task_of_strips_the_subject_only() -> None:
    assert ami.task_of("The project manager will email the slides.") == "Email the slides."
    assert ami.task_of("The UI and ID will send their design.") == "Send their design."
    assert ami.task_of("The team is going to meet again.") == "Meet again."
    assert (
        ami.task_of("The remote will be sold for 25 Euro.")
        == "The remote will be sold for 25 Euro."
    )
