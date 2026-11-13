"""STT-05: participant names (and later custom terms) sent as vocabulary hints."""

from app.services.stt_hints import MAX_HINT_CHARS, MAX_HINT_WORDS, MAX_HINTS, build_word_hints


def test_participants_become_hints_in_order_without_duplicates() -> None:
    assert build_word_hints(["Priya", "Ravi", "priya ", "Anita"]) == ["Priya", "Ravi", "Anita"]


def test_empty_and_blank_inputs_give_no_hints() -> None:
    assert build_word_hints([]) == []
    assert build_word_hints(["", "   "], terms=[" "]) == []


def test_terms_follow_participants_and_share_the_limit() -> None:
    hints = build_word_hints(["Priya"], terms=["Supabase", "FastAPI", "supabase"])
    assert hints == ["Priya", "Supabase", "FastAPI"]
    many = build_word_hints(
        [f"Person {i}" for i in range(40)], terms=[f"term{i}" for i in range(40)]
    )
    assert len(many) == MAX_HINTS == 50
    assert many[0] == "Person 0" and many[-1] == "term9"


def test_overlong_or_wordy_hints_are_dropped_not_truncated() -> None:
    long_name = "x" * (MAX_HINT_CHARS + 1)
    wordy = " ".join(["word"] * (MAX_HINT_WORDS + 1))
    assert build_word_hints([long_name, wordy, "Ravi"]) == ["Ravi"]


def test_whitespace_is_normalised_and_control_characters_removed() -> None:
    assert build_word_hints(["  Mary\t Ann  ", "Ra\x00vi"]) == ["Mary Ann", "Ravi"]


def test_number_only_hints_are_ignored() -> None:
    assert build_word_hints(["2026", "Q4 plan"]) == ["Q4 plan"]
