"""Compare two JSON-compatible values."""

METADATA = {
    "name": "json_diff",
    "domain": "algorithms",
    "description": "Report top-level keys added, removed, and changed.",
    "source_repo": "seed",
    "input_example": {"before": {"name": "EvoCore"}, "after": {"name": "EvoCore", "active": True}},
}


def run(payload: dict) -> dict:
    """Compare two mappings without modifying either input."""
    before = payload.get("before", {})
    after = payload.get("after", {})
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise TypeError("'before' and 'after' must be objects")
    before_keys = set(before)
    after_keys = set(after)
    return {
        "added": sorted(after_keys - before_keys),
        "removed": sorted(before_keys - after_keys),
        "changed": sorted(
            key
            for key in before_keys & after_keys
            if before[key] != after[key]
        ),
    }
