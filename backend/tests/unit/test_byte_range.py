import pytest

from app.services.byte_range import Unsatisfiable, parse_byte_range


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (None, None),
        ("bytes=0-99", (0, 99)),
        ("bytes=100-", (100, 999)),
        ("bytes=900-5000", (900, 999)),  # end clamped
        ("bytes=-100", (900, 999)),  # suffix: the last 100 bytes
        ("bytes=-5000", (0, 999)),
        ("BYTES = 5-6", (5, 6)),
        ("items=0-1", None),  # other unit
        ("bytes=0-1,5-6", None),  # several ranges: whole file
        ("bytes=abc-def", None),
        ("bytes=10-5", None),
        ("bytes=5", None),
    ],
)
def test_parse(header, expected) -> None:
    assert parse_byte_range(header, 1000) == expected


@pytest.mark.parametrize("header", ["bytes=1000-", "bytes=5000-6000", "bytes=-0"])
def test_unsatisfiable(header) -> None:
    with pytest.raises(Unsatisfiable):
        parse_byte_range(header, 1000)


def test_empty_file_sends_whole_body() -> None:
    assert parse_byte_range("bytes=0-1", 0) is None
