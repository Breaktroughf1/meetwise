from app.services.transcript_text import parse_transcript_text


def test_one_segment_per_line_with_speaker() -> None:
    segs = parse_transcript_text("PRIYA: Let's start.\n\nRavi: Sure.\nno speaker here")
    assert [(s.speaker, s.text) for s in segs] == [
        ("Priya", "Let's start."),
        ("Ravi", "Sure."),
        (None, "no speaker here"),
    ]
    assert [s.idx for s in segs] == [0, 1, 2]


def test_timestamps_are_parsed_to_ms() -> None:
    segs = parse_transcript_text("[01:05] Anita: Agreed.\n00:01:10 Ravi: Fine.\n1:02:03 Priya: x")
    assert [s.start_ms for s in segs] == [65_000, 70_000, 3_723_000]
    assert segs[0].speaker == "Anita"


def test_reader_notes_and_prose_with_colons_are_handled() -> None:
    segs = parse_transcript_text(
        "# note for readers\nRole-play script. Three readers: PRIYA, RAVI\nAnita Rao: Hello"
    )
    assert [(s.speaker, s.text) for s in segs] == [
        (None, "Role-play script. Three readers: PRIYA, RAVI"),
        ("Anita Rao", "Hello"),
    ]
