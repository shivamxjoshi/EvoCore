import json

import pytest

import evo_run
from core import daemon


def test_cli_runner_executes_registered_ability(tmp_path, monkeypatch):
    (tmp_path / "abilities").mkdir()
    (tmp_path / "abilities" / "registry.json").write_text(
        json.dumps({"abilities": [{"name": "text_analyzer"}]})
    )
    monkeypatch.setattr(evo_run, "ROOT", tmp_path)

    assert evo_run.run_ability("text_analyzer", {"text": "one two"}) == {
        "characters": 7,
        "words": 2,
        "lines": 1,
        "complexity": 1,
    }


def test_cli_runner_rejects_unregistered_and_invalid_names(tmp_path, monkeypatch):
    (tmp_path / "abilities").mkdir()
    (tmp_path / "abilities" / "registry.json").write_text(
        json.dumps({"abilities": []})
    )
    monkeypatch.setattr(evo_run, "ROOT", tmp_path)

    with pytest.raises(ValueError, match="not registered"):
        evo_run.run_ability("missing", {})
    with pytest.raises(ValueError, match="Invalid ability"):
        evo_run.run_ability("../text_analyzer", {})


def test_daemon_cycle_runs_all_lobes_then_assimilates(monkeypatch):
    calls = []

    def record_call(command, **kwargs):
        calls.append((command, kwargs))

    monkeypatch.setattr(daemon.subprocess, "run", record_call)
    daemon.run_cycle(offline=True)

    assert [
        command[command.index("--lobe") + 1] for command, _ in calls[:3]
    ] == ["algorithms", "automation", "data_science"]
    assert all("--offline" in command for command, _ in calls[:3])
    assert calls[3][0][-1] == "core.assimilator"
    assert all(options["cwd"] == daemon.ROOT for _, options in calls)
