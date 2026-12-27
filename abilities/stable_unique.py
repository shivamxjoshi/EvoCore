"""Generated deterministic ability."""

METADATA = {
    "name": "stable_unique",
    "domain": "algorithms",
    "description": "Remove duplicate JSON-compatible values while preserving order.",
    "input_example": {"items": [1, 2, 1]},
}

def run(payload: dict) -> dict:
    values = payload.get("items", [])
    if not isinstance(values, list):
        raise TypeError("'items' must be a list")
    result = []
    seen = set()
    for value in values:
        marker = repr(value)
        if marker not in seen:
            seen.add(marker)
            result.append(value)
    return {"items": result}
