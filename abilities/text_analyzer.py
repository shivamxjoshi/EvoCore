"""Basic deterministic text statistics."""

import re

METADATA = {
    "name": "text_analyzer",
    "domain": "algorithms",
    "description": "Count text statistics and estimate branching complexity.",
    "source_repo": "seed",
    "input_example": {"text": "EvoCore grows abilities."},
}


def run(payload: dict) -> dict:
    """Return simple, deterministic statistics for a text payload."""
    text = payload.get("text", "")
    if not isinstance(text, str):
        raise TypeError("'text' must be a string")
    words = text.split()
    complexity = 1 + len(
        re.findall(r"(?m)^\s*(?:if|elif|for|while|except|case)\b|&&|\|\|", text)
    )
    return {
        "characters": len(text),
        "words": len(words),
        "lines": len(text.splitlines()),
        "complexity": complexity,
    }
