import json
from urllib.error import URLError

import pytest

from core import assimilator, llm, lobe_agent
from core.executor import AbilityRouter
from core.healer import heal_file
from core.scout import GitHubScout


def test_scout_filters_licenses_and_returns_safe_excerpt():
    repos = GitHubScout(offline=True).search("stable unique")

    assert [repo["full_name"] for repo in repos] == ["example-org/algorithm-patterns"]
    assert repos[0]["license"] == "MIT"
    assert "<" not in repos[0]["excerpt"]
    assert repos[0]["code_snippets"] == ["result = list(dict.fromkeys(items))"]


@pytest.mark.parametrize(
    "source",
    [
        "import os\nos.system('echo unsafe')\n",
        "eval('1 + 1')\n",
        "import subprocess\nsubprocess.run(['echo', 'unsafe'], shell=True)\n",
        "subprocess.run(['echo', 'unsafe'], shell=True)\n",
    ],
)
def test_assimilator_rejects_unsafe_operations(source):
    with pytest.raises(ValueError):
        assimilator._check_source(source)


def test_offline_lobes_generate_verified_proposals(tmp_path, monkeypatch):
    root = tmp_path / "organism"
    (root / "abilities").mkdir(parents=True)
    (root / "abilities" / "registry.json").write_text(
        json.dumps({"generation": 0, "abilities": []})
    )
    monkeypatch.setattr(lobe_agent, "ROOT", root)

    for lobe in ("algorithms", "automation", "data_science"):
        proposal_dir = lobe_agent.propose(lobe, offline=True)
        assert proposal_dir is not None
        manifest = json.loads((proposal_dir / "manifest.json").read_text())
        ability = (proposal_dir / manifest["ability_file"]).read_text()
        test = (proposal_dir / manifest["test_file"]).read_text()
        assimilator._verify_proposal(
            manifest["name"], ability, test, manifest["test_file"]
        )


def test_end_to_end_ability_assimilation(tmp_path, monkeypatch):
    root = tmp_path / "organism"
    proposals = root / "proposals" / "algorithms"
    proposals.mkdir(parents=True)
    for folder in ("abilities", "tests", "web"):
        (root / folder).mkdir()
    (root / "abilities" / "__init__.py").write_text("")
    (root / "abilities" / "registry.json").write_text(
        json.dumps({"generation": 0, "abilities": []})
    )
    (root / "web" / "evolution_log.json").write_text(
        json.dumps({"generation": 0, "last_evolution": None, "abilities": []})
    )
    (root / "evo_config.yaml").write_text(
        "max_new_abilities_per_run: 3\nallowed_licenses: [MIT]\n"
    )
    monkeypatch.setattr(assimilator, "ROOT", root)
    monkeypatch.setattr(
        assimilator,
        "load_config",
        lambda: {
            "max_new_abilities_per_run": 3,
            "parallel_lobes": ["algorithms", "automation", "data_science"],
        },
    )
    (proposals / "toy.py").write_text(
        'METADATA = {"name": "toy", "domain": "algorithms", "input_example": {"value": 2}}\n\n'
        "def run(payload: dict) -> dict:\n"
        "    return {'value': payload.get('value', 0) + 1}\n"
    )
    (proposals / "test_ability_toy.py").write_text(
        "from abilities.toy import run\n\n\n"
        "def test_run():\n"
        "    assert run({'value': 2}) == {'value': 3}\n"
    )
    (proposals / "manifest.json").write_text(
        json.dumps(
            {
                "name": "toy",
                "domain": "algorithms",
                "description": "Increment an integer.",
                "source_repo": "example-org/algorithm-patterns",
                "ability_file": "toy.py",
                "test_file": "test_ability_toy.py",
            }
        )
    )

    rejected = []
    assimilated = assimilator.assimilate(root / "proposals", rejected=rejected)
    assert assimilated == ["toy"], rejected
    assert rejected == []
    registry = json.loads((root / "abilities" / "registry.json").read_text())
    log = json.loads((root / "web" / "evolution_log.json").read_text())
    assert registry["generation"] == 1
    assert registry["abilities"][0]["name"] == "toy"
    assert log["abilities"][0]["test_proof"].endswith("pytest passed")
    assert (root / "tests" / "test_ability_toy.py").exists()


def test_lobe_can_propose_an_upgrade_for_registered_ability(tmp_path, monkeypatch):
    root = tmp_path / "organism"
    (root / "abilities").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "abilities" / "registry.json").write_text(
        json.dumps({"generation": 1, "abilities": [{"name": "stable_unique"}]})
    )
    (root / "abilities" / "stable_unique.py").write_text(
        "def run(payload: dict) -> dict:\n    return {'items': payload['items']}\n"
    )
    (root / "tests" / "test_ability_stable_unique.py").write_text(
        "def test_existing_behavior():\n    assert True\n"
    )
    monkeypatch.setattr(lobe_agent, "ROOT", root)

    proposal_dir = lobe_agent.propose(
        "algorithms", "stable_unique", offline=True
    )

    manifest = json.loads((proposal_dir / "manifest.json").read_text())
    assert manifest["operation"] == "upgrade"
    ability = (proposal_dir / manifest["ability_file"]).read_text()
    test = (proposal_dir / manifest["test_file"]).read_text()
    assimilator._verify_proposal(
        manifest["name"], ability, test, manifest["test_file"]
    )
    assimilator._validate_upgrade(
        manifest["name"],
        ability,
        test,
        (root / "abilities" / "stable_unique.py").read_text(),
        (root / "tests" / "test_ability_stable_unique.py").read_text(),
    )


def test_unknown_target_ability_is_prioritized_as_a_new_module(tmp_path, monkeypatch):
    root = tmp_path / "organism"
    (root / "abilities").mkdir(parents=True)
    (root / "abilities" / "registry.json").write_text(
        json.dumps({"generation": 0, "abilities": []})
    )
    monkeypatch.setattr(lobe_agent, "ROOT", root)

    proposal_dir = lobe_agent.propose(
        "algorithms", "My New Ability", offline=True
    )

    manifest = json.loads((proposal_dir / "manifest.json").read_text())
    assert manifest["name"] == "my_new_ability"
    assert manifest["operation"] == "create"
    assert (proposal_dir / "my_new_ability.py").exists()


def test_llm_fails_over_from_gemini_to_openrouter(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "router-test")
    calls = []

    class Response:
        def __init__(self, value):
            self.value = value

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return json.dumps(self.value).encode()

    def fake_urlopen(request, timeout):
        calls.append(request)
        assert timeout == 30
        if "generativelanguage.googleapis.com" in request.full_url:
            raise URLError("Gemini unavailable")
        return Response(
            {"choices": [{"message": {"content": '{"code": "ok"}'}}]}
        )

    monkeypatch.setattr(llm, "urlopen", fake_urlopen)

    assert llm.generate_json("system", "user", temperature=0, max_tokens=50) == {
        "code": "ok"
    }
    assert len(calls) == 2
    assert calls[0].get_header("X-goog-api-key") == "gemini-test"
    assert calls[1].get_header("Authorization") == "Bearer router-test"
    assert json.loads(calls[1].data)["model"].endswith(":free")


def test_llm_reports_failure_when_both_providers_fail(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "router-test")

    def fail_request(*_args, **_kwargs):
        raise URLError("offline")

    monkeypatch.setattr(llm, "urlopen", fail_request)

    with pytest.raises(RuntimeError, match="All configured LLM providers failed"):
        llm.generate_json("system", "user", temperature=0, max_tokens=50)


def test_assimilator_requires_upgrades_to_add_tests():
    source = "METADATA = {'input_example': {}}\n"
    old_tests = "def test_existing():\n    assert True\n"
    with pytest.raises(ValueError, match="add at least one new test"):
        assimilator._validate_upgrade(
            "toy",
            source + "VALUE = 1\n",
            old_tests,
            source,
            old_tests,
        )


def test_assimilator_replaces_only_a_verified_upgrade(tmp_path, monkeypatch):
    root = tmp_path / "organism"
    proposal_dir = root / "proposals" / "algorithms"
    for folder in ("abilities", "tests", "web"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    (root / "abilities" / "__init__.py").write_text("")
    (root / "abilities" / "registry.json").write_text(
        json.dumps(
            {
                "generation": 1,
                "abilities": [
                    {
                        "name": "toy",
                        "domain": "algorithms",
                        "description": "Original",
                    }
                ],
            }
        )
    )
    (root / "abilities" / "toy.py").write_text(
        'METADATA = {"name": "toy", "domain": "algorithms", '
        '"description": "Original", "input_example": {"value": 2}}\n\n'
        "def run(payload: dict) -> dict:\n"
        "    return {'value': payload.get('value', 0) + 1}\n"
    )
    (root / "tests" / "test_ability_toy.py").write_text(
        "def test_original_behavior():\n    assert True\n"
    )
    (root / "web" / "evolution_log.json").write_text(
        json.dumps(
            {
                "generation": 1,
                "last_evolution": None,
                "abilities": [{"name": "toy", "description": "Original"}],
            }
        )
    )
    (root / "evo_config.yaml").write_text(
        "max_new_abilities_per_run: 3\nallowed_licenses: [MIT]\n"
    )
    proposal_dir.mkdir(parents=True)
    source = (
        'METADATA = {"name": "toy", "domain": "algorithms", '
        '"description": "Enhanced", "input_example": {"value": 2, "double": True}}\n\n'
        "def run(payload: dict) -> dict:\n"
        "    value = payload.get('value', 0) + 1\n"
        "    if payload.get('double', False):\n"
        "        value *= 2\n"
        "    return {'value': value}\n"
    )
    test_source = (
        "from abilities.toy import run\n\n\n"
        "def test_original_behavior_is_preserved():\n"
        "    assert run({'value': 2}) == {'value': 3}\n\n\n"
        "def test_optional_double_feature():\n"
        "    assert run({'value': 2, 'double': True}) == {'value': 6}\n"
    )
    (proposal_dir / "toy.py").write_text(source)
    (proposal_dir / "test_ability_toy.py").write_text(test_source)
    (proposal_dir / "manifest.json").write_text(
        json.dumps(
            {
                "name": "toy",
                "domain": "algorithms",
                "description": "Enhanced",
                "source_repo": "seed",
                "ability_file": "toy.py",
                "test_file": "test_ability_toy.py",
                "operation": "upgrade",
            }
        )
    )
    monkeypatch.setattr(assimilator, "ROOT", root)
    monkeypatch.setattr(
        assimilator,
        "load_config",
        lambda: {
            "max_new_abilities_per_run": 3,
            "parallel_lobes": ["algorithms", "automation", "data_science"],
        },
    )

    rejected = []
    assert assimilator.assimilate(root / "proposals", rejected=rejected) == ["toy"], rejected
    registry = json.loads((root / "abilities" / "registry.json").read_text())
    log = json.loads((root / "web" / "evolution_log.json").read_text())
    assert registry["generation"] == 2
    assert registry["abilities"] == [
        {
            "name": "toy",
            "domain": "algorithms",
            "description": "Enhanced",
            "input_example": {"value": 2, "double": True},
            "source_repo": "seed",
            "test_status": "passed",
            "invocation_count": 0,
            "last_used": None,
            "self_uses": 0,
        }
    ]
    assert len(log["abilities"]) == 1
    assert log["abilities"][0]["generation"] == 2


def test_executor_records_autonomous_invocations(tmp_path):
    root = tmp_path / "organism"
    (root / "abilities").mkdir(parents=True)
    (root / "web").mkdir()
    (root / "abilities" / "sample.py").write_text(
        "def run(payload: dict) -> dict:\n"
        "    return {'value': payload.get('value', 0) + 1}\n"
    )
    (root / "abilities" / "registry.json").write_text(
        json.dumps({"generation": 0, "abilities": [{"name": "sample"}]})
    )
    (root / "web" / "evolution_log.json").write_text(
        json.dumps({"generation": 0, "abilities": [{"name": "sample"}]})
    )
    router = AbilityRouter(root)

    assert router.invoke("sample", {"value": 2}, reason="test cycle") == {"value": 3}
    router.invoke("sample", {}, reason="second cycle")

    registry = json.loads((root / "abilities" / "registry.json").read_text())
    log = json.loads((root / "web" / "evolution_log.json").read_text())
    assert registry["abilities"][0]["invocation_count"] == 2
    assert registry["abilities"][0]["last_used"]
    assert log["abilities"][0]["self_uses"] == 2
    assert len(log["self_invocations"]) == 2


def test_healer_patches_and_logs_a_broken_file(tmp_path):
    root = tmp_path / "organism"
    for folder in ("core", "tests", "web"):
        (root / folder).mkdir(parents=True)
    broken = root / "core" / "broken.py"
    broken.write_text("def run(payload: dict) -> dict\n    return {'ok': True}\n")
    (root / "tests" / "test_sample.py").write_text(
        "def test_sample():\n    assert True\n"
    )
    (root / "web" / "app.js").write_text("const ready = true;\n")

    assert heal_file(
        "core/broken.py",
        "SyntaxError: expected ':' line 1",
        root=root,
        offline=True,
    )
    assert broken.read_text().startswith("def run(payload: dict) -> dict:\n")
    entries = json.loads((root / "metrics" / "healed_errors.json").read_text())
    assert entries[0]["patched_file"] == "core/broken.py"
    assert entries[0]["root_cause"] == "Added the missing function-definition colon."
    assert entries[0]["signature"]
    assert entries[0]["timestamp"]


def test_composite_proposal_can_call_a_registered_ability():
    source = (
        "from abilities.text_analyzer import run as analyze\n\n"
        "METADATA = {'input_example': {'text': 'one two'}}\n\n"
        "def run(payload: dict) -> dict:\n"
        "    return analyze(payload)\n"
    )
    test_source = (
        "from abilities.composite import run\n\n\n"
        "def test_composite_uses_registered_analyzer():\n"
        "    assert run({'text': 'one two'})['words'] == 2\n"
    )

    assimilator._verify_proposal(
        "composite", source, test_source, "test_ability_composite.py"
    )
