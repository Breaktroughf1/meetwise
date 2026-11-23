import uuid

from app.services.assignment import assignment_for, name_keys

ME = uuid.uuid4()


def test_name_keys_full_name_and_first_word():
    assert name_keys("  Ravi   Kumar ") == {"ravi kumar", "ravi"}
    assert name_keys("Anita") == {"anita"}


def test_name_keys_empty():
    assert name_keys(None) == set()
    assert name_keys("   ") == set()


def test_linked_wins_over_name():
    assert assignment_for("Anita", ME, ME, name_keys("Ravi")) == "linked"


def test_name_match_is_case_and_space_insensitive():
    keys = name_keys("Ravi Kumar")
    assert assignment_for("RAVI", None, ME, keys) == "name"
    assert assignment_for(" ravi  kumar ", None, ME, keys) == "name"


def test_no_match_for_other_people_or_partial_names():
    keys = name_keys("Ravi Kumar")
    assert assignment_for("Anita", None, ME, keys) is None
    assert assignment_for("Ravindra", None, ME, keys) is None
    assert assignment_for("Kumar", None, ME, keys) is None
    assert assignment_for(None, None, ME, keys) is None


def test_linked_to_someone_else_is_not_mine():
    assert assignment_for("Ravi", uuid.uuid4(), ME, name_keys("Ravi")) is None


def test_no_display_name_only_links_count():
    assert assignment_for("Ravi", None, ME, set()) is None
