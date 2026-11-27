from app.services.diarization import SpeakerTurn, assign_speakers, speaker_names
from app.services.providers.base import Utterance


def u(start: int | None, end: int | None, text: str = "words") -> Utterance:
    return Utterance(start_ms=start, end_ms=end, speaker="Speaker 1", text=text)


TURNS = [
    SpeakerTurn(0, 4_000, "SPEAKER_01"),
    SpeakerTurn(4_000, 9_000, "SPEAKER_00"),
    SpeakerTurn(9_500, 12_000, "SPEAKER_01"),
]


def test_names_follow_first_appearance() -> None:
    assert speaker_names(TURNS) == {"SPEAKER_01": "Speaker 1", "SPEAKER_00": "Speaker 2"}


def test_each_utterance_gets_the_speaker_who_talks_most() -> None:
    out = assign_speakers([u(0, 3_500), u(3_000, 8_000), u(9_600, 11_000)], TURNS)
    assert [x.speaker for x in out] == ["Speaker 1", "Speaker 2", "Speaker 1"]


def test_gap_uses_the_nearest_turn() -> None:
    assert assign_speakers([u(9_200, 9_450)], TURNS)[0].speaker == "Speaker 1"  # 9.5 s turn
    assert assign_speakers([u(20_000, 21_000)], TURNS)[0].speaker == "Speaker 1"


def test_text_and_times_never_change() -> None:
    src = [u(0, 3_500, "Hello team")]
    out = assign_speakers(src, TURNS)
    assert (out[0].text, out[0].start_ms, out[0].end_ms) == ("Hello team", 0, 3_500)


def test_no_turns_or_no_timestamps_keep_the_label() -> None:
    src = [u(None, None), u(0, 1_000)]
    assert assign_speakers(src, []) == src
    assert assign_speakers(src, TURNS)[0].speaker == "Speaker 1"


def test_tie_goes_to_the_earlier_speaker() -> None:
    turns = [SpeakerTurn(0, 1_000, "B"), SpeakerTurn(1_000, 2_000, "A")]
    assert assign_speakers([u(500, 1_500)], turns)[0].speaker == "Speaker 1"
