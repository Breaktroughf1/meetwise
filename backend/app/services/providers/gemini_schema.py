"""Gemini-compatible copy of a Pydantic JSON schema (newer Gemini models reject some keywords).

The model is only *guided* by this schema; the full Pydantic model still validates every reply
(lengths, counts, dates), and invalid replies go through the repair retry (docs/08 §5.2). So
simplifying what is sent loosens nothing that code checks. Dropped limits become plain-language
`description` hints so the model still sees them.
"""

import copy
from typing import Any

# Keywords removed from the copy sent to Gemini (validation keeps them on our side).
STRIPPED = {"title", "default", "format", "maxLength", "minLength", "maxItems", "minItems", "$defs"}


def _hint(node: dict[str, Any]) -> str | None:
    hints = []
    if node.get("format") == "date":
        hints.append("ISO date YYYY-MM-DD")
    if "maxLength" in node:
        hints.append(f"at most {node['maxLength']} characters")
    lo, hi = node.get("minItems"), node.get("maxItems")
    if lo is not None and hi is not None:
        hints.append(f"{lo} to {hi} items")
    elif hi is not None:
        hints.append(f"at most {hi} items")
    elif lo is not None:
        hints.append(f"at least {lo} items")
    return "; ".join(hints) or None


def _convert(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, list):
        return [_convert(n, defs) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:  # inline definitions: "#/$defs/Name"
        return _convert(defs[node["$ref"].rsplit("/", 1)[-1]], defs)
    if "anyOf" in node:  # Optional[X] -> X with type [x, "null"]
        options = node["anyOf"]
        others = [o for o in options if o.get("type") != "null"]
        if len(others) == 1 and len(options) == 2:
            inner = _convert(others[0], defs)
            hint = _hint(others[0])
            inner["type"] = [inner["type"], "null"]
            if hint and "description" not in inner:
                inner["description"] = hint
            return inner
    out: dict[str, Any] = {}
    for key, value in node.items():
        if key in STRIPPED or key == "anyOf":
            continue
        if key == "properties":
            out[key] = {name: _convert(sub, defs) for name, sub in value.items()}
        else:
            out[key] = _convert(value, defs)
    hint = _hint(node)
    if hint:
        out["description"] = f"{node['description']} ({hint})" if "description" in node else hint
    if "anyOf" in node and "anyOf" not in out:
        out["anyOf"] = _convert(node["anyOf"], defs)  # unusual unions are passed through
    return out


def to_gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    original = copy.deepcopy(schema)
    return _convert(original, original.get("$defs", {}))
