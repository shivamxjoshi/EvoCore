import pytest

from abilities.json_diff import run as diff
from abilities.text_analyzer import run as analyze


def test_text_analyzer_counts_text():
    assert analyze({"text": "one two\nthree"}) == {
        "characters": 13,
        "words": 3,
        "lines": 2,
    }


def test_text_analyzer_rejects_non_string():
    with pytest.raises(TypeError):
        analyze({"text": 4})


def test_json_diff_reports_top_level_changes():
    assert diff({"before": {"a": 1, "b": 2}, "after": {"a": 3, "c": 4}}) == {
        "added": ["c"],
        "removed": ["b"],
        "changed": ["a"],
    }
