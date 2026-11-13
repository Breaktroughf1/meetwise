"""RR/AI: the schema sent to Gemini is a simplified copy; Pydantic still validates the full one."""

import json

from app.schemas.analysis import MeetingAnalysis
from app.services.providers.gemini_schema import STRIPPED, to_gemini_schema


def walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def test_no_unsupported_keywords_or_references_remain() -> None:
    schema = to_gemini_schema(MeetingAnalysis.model_json_schema())
    text = json.dumps(schema)
    assert "$ref" not in text and "$defs" not in text and "anyOf" not in text
    for node in walk(schema):
        assert not (set(node) & STRIPPED), node


def test_structure_is_kept() -> None:
    schema = to_gemini_schema(MeetingAnalysis.model_json_schema())
    assert schema["required"] == [
        "overview",
        "key_points",
        "decisions",
        "action_items",
        "open_questions",
    ]
    item = schema["properties"]["action_items"]["items"]
    assert item["type"] == "object"
    assert item["required"] == list(
        MeetingAnalysis.model_fields["action_items"].annotation.__args__[0].model_fields
    )
    assert item["properties"]["owner"]["type"] == ["string", "null"]  # nullable, never invented
    assert item["properties"]["confidence"] == {"type": "string", "enum": ["high", "medium", "low"]}
    assert item["properties"]["segment_idx"]["type"] == ["integer", "null"]
    assert (
        schema["properties"]["key_points"]["items"]["properties"]["points"]["items"]["type"]
        == "string"
    )


def test_dropped_limits_are_kept_as_plain_language_hints() -> None:
    schema = to_gemini_schema(MeetingAnalysis.model_json_schema())
    item = schema["properties"]["action_items"]["items"]["properties"]
    assert "YYYY-MM-DD" in item["due_date"]["description"]
    assert "at most 300 characters" in item["task"]["description"]
    assert "at most 50 items" in schema["properties"]["decisions"]["description"]
    points = schema["properties"]["key_points"]["items"]["properties"]["points"]
    assert "1 to 5 items" in points["description"]


def test_input_schema_is_not_modified() -> None:
    original = MeetingAnalysis.model_json_schema()
    before = json.dumps(original, sort_keys=True)
    to_gemini_schema(original)
    assert json.dumps(original, sort_keys=True) == before
