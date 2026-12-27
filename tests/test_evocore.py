import json

import pytest

from core import assimilator, lobe_agent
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
        'METADATA = {"name": "toy", "domain": "algorithms"}\n\n'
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
