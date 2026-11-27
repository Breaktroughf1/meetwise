"""PRV-03 helpers: values become JSON-safe and rows are grouped per meeting."""

import json
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from app.services.data_export import _by_meeting, _plain


def test_plain_values_are_json_safe() -> None:
    uid = uuid.uuid4()
    values = [
        _plain(date(2026, 11, 15)),
        _plain(datetime(2026, 11, 15, 8, 0, tzinfo=UTC)),
        _plain(uid),
        _plain(Decimal("0.0125")),
        _plain("text"),
        _plain(None),
    ]
    assert values == ["2026-11-15", "2026-11-15T08:00:00+00:00", str(uid), 0.0125, "text", None]
    json.dumps(values)


def test_rows_grouped_by_meeting_without_the_key() -> None:
    rows = [
        {"meeting_id": "a", "idx": 0},
        {"meeting_id": "b", "idx": 0},
        {"meeting_id": "a", "idx": 1},
    ]
    assert _by_meeting(rows) == {"a": [{"idx": 0}, {"idx": 1}], "b": [{"idx": 0}]}
