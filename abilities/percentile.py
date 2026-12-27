"""Generated deterministic ability."""

METADATA = {'name': 'percentile', 'domain': 'data_science', 'description': 'Compute the nearest-rank percentile of numeric observations.', 'input_example': {'values': [1, 2, 3, 4], 'percentile': 75}}

def run(payload: dict) -> dict:
    values = payload.get("values", [])
    percentile = payload.get("percentile", 50)
    if not isinstance(values, list):
        raise TypeError("'values' must be a list")
    if not values:
        raise ValueError("'values' must be a non-empty list")
    if not all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values):
        raise TypeError("'values' must contain numbers")
    if not isinstance(percentile, (int, float)) or isinstance(percentile, bool):
        raise TypeError("'percentile' must be numeric")
    if not 0 <= percentile <= 100:
        raise ValueError("'percentile' must be between 0 and 100")
    ordered = sorted(values)
    index = max(0, int((percentile / 100) * len(ordered) + 0.999999) - 1)
    return {"value": ordered[index]}
