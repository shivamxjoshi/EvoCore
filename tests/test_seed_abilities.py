import importlib
import json
from pathlib import Path

import pytest

from abilities.json_diff import run as diff
from abilities.text_analyzer import run as analyze


def test_text_analyzer_counts_text():
    assert analyze({"text": "one two\nthree"}) == {
        "characters": 13,
        "words": 3,
        "lines": 2,
        "complexity": 1,
    }


def test_text_analyzer_estimates_branching_complexity():
    assert analyze({"text": "if ready:\n    for item in items:\n        pass"})[
        "complexity"
    ] == 3


def test_text_analyzer_rejects_non_string():
    with pytest.raises(TypeError):
        analyze({"text": 4})


def test_json_diff_reports_top_level_changes():
    assert diff({"before": {"a": 1, "b": 2}, "after": {"a": 3, "c": 4}}) == {
        "added": ["c"],
        "removed": ["b"],
        "changed": ["a"],
    }


def test_registry_and_dashboard_examples_match_ability_metadata():
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "abilities" / "registry.json").read_text())
    evolution_log = json.loads((root / "web" / "evolution_log.json").read_text())
    dashboard_examples = {
        item["name"]: item["input_example"] for item in evolution_log["abilities"]
    }

    for ability in registry["abilities"]:
        metadata = importlib.import_module(f"abilities.{ability['name']}").METADATA
        assert ability["input_example"] == metadata["input_example"]
        assert dashboard_examples[ability["name"]] == metadata["input_example"]
