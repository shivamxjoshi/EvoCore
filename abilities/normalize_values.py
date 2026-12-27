"""Generated deterministic ability."""

METADATA = {
    "name": "normalize_values",
    "domain": "data_science",
    "description": "Min-max normalize a numeric list, handling constant inputs.",
    "input_example": {"values": [2, 4, 6]},
}

def run(payload: dict) -> dict:
    values = payload.get("values", [])
    if not isinstance(values, list) or not all(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        for value in values
    ):
        raise TypeError("'values' must be a list of numbers")
    if not values:
        return {"values": []}
    low, high = min(values), max(values)
    if low == high:
        return {"values": [0.0 for _ in values]}
    return {"values": [(value - low) / (high - low) for value in values]}
