"""Evidence matcher (BR-11, AI-12, ADR-008). Written before the implementation."""

from app.services.evidence import verify_evidence

SEGMENTS = [
    "Okay, let's start. Thanks for joining.",
    "Ravi, can you write the API spec for the upload and meeting endpoints?",
    "Yes, I'll send the API spec by Friday.",
    "Also, someone should update the project slides with the new architecture diagram.",
    "Sure.",
]


def test_exact_quote_matches_its_segment() -> None:
    r = verify_evidence("Yes, I'll send the API spec by Friday.", SEGMENTS, 2)
    assert r.verified is True
    assert r.segment_idx == 2


def test_small_transcription_differences_still_match() -> None:
    r = verify_evidence("yes ill send the API spec by friday", SEGMENTS, 2)
    assert r.verified is True


def test_curly_quotes_and_speaker_prefix_are_normalised() -> None:
    r = verify_evidence("Ravi: Yes, I\u2019ll send the API spec by Friday", SEGMENTS, 2)
    assert r.verified is True


def test_wrong_segment_index_is_corrected() -> None:
    r = verify_evidence("someone should update the project slides", SEGMENTS, 0)
    assert r.verified is True
    assert r.segment_idx == 3


def test_quote_not_in_transcript_is_not_verified() -> None:  # TC-19
    r = verify_evidence("Anita will deploy the app to production on Monday.", SEGMENTS, 2)
    assert r.verified is False


def test_long_invented_quote_containing_a_short_segment_is_not_verified() -> None:
    r = verify_evidence(
        "Sure. I will also finish the whole backend and the deployment.", SEGMENTS, 4
    )
    assert r.verified is False


def test_quote_spanning_two_segments_matches() -> None:
    quote = "endpoints? Yes, I'll send the API spec by Friday."
    assert verify_evidence(quote, SEGMENTS, 1).verified is True


def test_empty_quote_or_transcript_is_not_verified() -> None:
    assert verify_evidence("", SEGMENTS, 0).verified is False
    assert verify_evidence("anything", [], None).verified is False


def test_out_of_range_index_is_handled() -> None:
    r = verify_evidence("Yes, I'll send the API spec by Friday.", SEGMENTS, 99)
    assert (r.verified, r.segment_idx) == (True, 2)
