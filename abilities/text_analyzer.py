"""Basic deterministic text statistics."""

METADATA = {
    "name": "text_analyzer",
    "domain": "algorithms",
    "description": "Count words, characters, and lines in text.",
    "source_repo": "seed",
    "input_example": {"text": "EvoCore grows abilities."},
}


def run(payload: dict) -> dict:
    """Return simple, deterministic statistics for a text payload."""
    text = payload.get("text", "")
    if not isinstance(text, str):
        raise TypeError("'text' must be a string")
    words = text.split()
    return {
        "characters": len(text),
        "words": len(words),
        "lines": len(text.splitlines()),
    }
