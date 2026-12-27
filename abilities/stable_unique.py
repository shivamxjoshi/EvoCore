"""Generated deterministic ability."""

METADATA = {'name': 'stable_unique', 'domain': 'algorithms', 'description': 'Remove duplicate JSON-compatible values while preserving order.', 'input_example': {'items': [1, 2, 1, {'a': 1}, {'a': 1}]}}

import json


def run(payload: dict) -> dict:
    values = payload.get("items", [])
    if not isinstance(values, list):
        raise TypeError("'items' must be a list")
    result = []
    seen = set()
    for value in values:
        marker = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
        if marker not in seen:
            seen.add(marker)
            result.append(value)
    return {"items": result}
