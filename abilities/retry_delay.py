"""Generated deterministic ability."""

METADATA = {'name': 'retry_delay', 'domain': 'automation', 'description': 'Calculate capped exponential retry delays with an optional base.', 'input_example': {'attempt': 3, 'base_seconds': 2, 'max_seconds': 10}}

def run(payload: dict) -> dict:
    attempt = payload.get("attempt", 0)
    base = payload.get("base_seconds", 1)
    maximum = payload.get("max_seconds", 60)
    if not all(isinstance(value, int) and not isinstance(value, bool) for value in (attempt, base, maximum)):
        raise TypeError("attempt, base_seconds, and max_seconds must be integers")
    if attempt < 0 or base < 0 or maximum < 0:
        raise ValueError("retry values must not be negative")
    return {"delay_seconds": min(base * (2 ** attempt), maximum)}
