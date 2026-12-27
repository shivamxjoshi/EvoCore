"""Lint, test, and register isolated proposals that pass the assimilation gate."""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from core.settings import ROOT, load_config

try:
    import resource
except ImportError:
    resource = None

_ALLOWED_IMPORTS = {
    "collections",
    "csv",
    "datetime",
    "functools",
    "itertools",
    "json",
    "math",
    "re",
    "statistics",
    "string",
    "typing",
    "abilities",
}
_DANGEROUS_NAMES = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "getattr",
    "globals",
    "locals",
    "vars",
    "breakpoint",
    "input",
}


def _check_source(source: str, *, is_test: bool = False) -> None:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = (
                [alias.name.split(".")[0] for alias in node.names]
                if isinstance(node, ast.Import)
                else [(node.module or "").split(".")[0]]
            )
            allowed = _ALLOWED_IMPORTS | (
                {"abilities", "pytest"} if is_test else set()
            )
            if any(module not in allowed for module in modules):
                raise ValueError("Proposal imports a module outside the safe allowlist")
        if isinstance(node, ast.Name) and node.id in _DANGEROUS_NAMES:
            raise ValueError(f"Proposal uses forbidden operation: {node.id}")
        if isinstance(node, ast.Attribute) and (
            node.attr in {"system", "popen", "spawn", "exec", "eval"}
            or node.attr.startswith("__")
            or node.attr.endswith("__")
        ):
            raise ValueError(f"Proposal uses forbidden attribute: {node.attr}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in _DANGEROUS_NAMES:
                raise ValueError(f"Proposal uses forbidden operation: {node.func.id}")
            if node.func.id == "open":
                raise ValueError("Proposal may not perform file I/O")
        if (
            isinstance(node, ast.keyword)
            and node.arg == "shell"
            and isinstance(node.value, ast.Constant)
            and node.value.value is True
        ):
            raise ValueError("Proposal may not use shell=True")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError("Proposal may not access dunder names")


def _run(command: list[str], cwd: Path, timeout: int = 30) -> None:
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(cwd)}

    def limit_child_resources() -> None:
        if resource is not None:
            resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
            memory_limit = 512 * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))

    result = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        preexec_fn=limit_child_resources if os.name == "posix" else None,
    )
    if result.returncode:
        raise RuntimeError(
            f"{' '.join(command)} failed:\n{result.stdout}\n{result.stderr}"
        )


def _registry() -> dict:
    return json.loads((ROOT / "abilities" / "registry.json").read_text())


def _metadata(source: str, name: str) -> dict:
    tree = ast.parse(source)
    assignment = next(
        (
            node
            for node in tree.body
            if (
                isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name) and target.id == "METADATA"
                    for target in node.targets
                )
            )
            or (
                isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id == "METADATA"
            )
        ),
        None,
    )
    if assignment is None or assignment.value is None:
        raise ValueError(f"{name} must define METADATA")
    try:
        metadata = ast.literal_eval(assignment.value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{name} METADATA must contain literal values") from exc
    if not isinstance(metadata, dict):
        raise TypeError(f"{name} METADATA must be a mapping")
    if not isinstance(metadata.get("input_example"), dict):
        raise TypeError(f"{name} METADATA must define an input_example mapping")
    return metadata


def _validate_upgrade(
    name: str, source: str, test_source: str, existing_source: str, existing_test: str
) -> None:
    if source == existing_source:
        raise ValueError(f"{name} upgrade must change the ability implementation")
    previous_tests = {
        node.name
        for node in ast.walk(ast.parse(existing_test))
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    }
    proposed_tests = {
        node.name
        for node in ast.walk(ast.parse(test_source))
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    }
    if not proposed_tests - previous_tests:
        raise ValueError(f"{name} upgrade must add at least one new test")


def _save_registry(registry: dict) -> None:
    (ROOT / "abilities" / "registry.json").write_text(
        json.dumps(registry, indent=2) + "\n", encoding="utf-8"
    )


def _validate_manifest(manifest: dict, manifest_path: Path) -> tuple[str, Path, Path]:
    name = manifest["name"]
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,59}", name):
        raise ValueError("Proposal name is not a valid ability identifier")
    if manifest["ability_file"] != f"{name}.py":
        raise ValueError("Ability file must match its declared module name")
    if manifest["test_file"] != f"test_ability_{name}.py":
        raise ValueError("Test file must match its declared module name")
    if manifest["domain"] not in load_config()["parallel_lobes"]:
        raise ValueError("Proposal domain is not a configured lobe")
    if not isinstance(manifest["description"], str) or not isinstance(
        manifest["source_repo"], str
    ):
        raise TypeError("Proposal description and source repository must be strings")
    ability_path = manifest_path.parent / f"{name}.py"
    test_path = manifest_path.parent / f"test_ability_{name}.py"
    if ability_path.is_symlink() or test_path.is_symlink():
        raise ValueError("Proposal files may not be symbolic links")
    return name, ability_path, test_path


def _verify_proposal(
    name: str, source: str, test_source: str, test_name: str
) -> None:
    _check_source(source)
    _check_source(test_source, is_test=True)
    tree = ast.parse(source)
    run_function = next(
        (
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "run"
        ),
        None,
    )
    if run_function is None:
        raise ValueError(f"{name} must define run(payload: dict) -> dict")
    if (
        not run_function.args.args
        or run_function.args.args[0].arg != "payload"
        or not isinstance(run_function.args.args[0].annotation, ast.Name)
        or run_function.args.args[0].annotation.id != "dict"
        or not isinstance(run_function.returns, ast.Name)
        or run_function.returns.id != "dict"
    ):
        raise ValueError(f"{name} must define run(payload: dict) -> dict")
    _metadata(source, name)

    with tempfile.TemporaryDirectory(prefix="evocore-verify-") as temp:
        sandbox = Path(temp)
        (sandbox / "tests").mkdir()
        test_abilities = sandbox / "tests" / "abilities"
        test_abilities.mkdir()
        (test_abilities / "__init__.py").write_text("")
        for ability_file in (ROOT / "abilities").glob("*.py"):
            if ability_file.name not in {"__init__.py", f"{name}.py"}:
                shutil.copyfile(ability_file, test_abilities / ability_file.name)
        (test_abilities / f"{name}.py").write_text(source)
        (sandbox / "tests" / test_name).write_text(test_source)
        _run(
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                f"tests/abilities/{name}.py",
                f"tests/{test_name}",
            ],
            sandbox,
        )
        _run(
            [
                sys.executable,
                "-I",
                "-m",
                "pytest",
                "-q",
                f"tests/{test_name}",
            ],
            sandbox,
        )


def assimilate(
    proposals_root: Path | None = None, *, rejected: list[dict] | None = None
) -> list[str]:
    root = proposals_root or ROOT / "proposals"
    config = load_config()
    registry = _registry()
    registry_before = json.loads(json.dumps(registry))
    log_path = ROOT / "web" / "evolution_log.json"
    evolution_log = json.loads(log_path.read_text())
    assimilated = []
    manifests = sorted(root.glob("*/manifest.json")) if root.exists() else []
    limit = config["max_new_abilities_per_run"]

    for manifest_path in manifests:
        if len(assimilated) >= limit:
            break
        try:
            manifest = json.loads(manifest_path.read_text())
            name, ability_path, test_path = _validate_manifest(
                manifest, manifest_path
            )
            existing_index = next(
                (
                    index
                    for index, item in enumerate(registry["abilities"])
                    if item["name"] == name
                ),
                None,
            )
            operation = manifest.get("operation", "create")
            if operation not in {"create", "upgrade"}:
                raise ValueError("Proposal operation must be create or upgrade")
            if operation == "create" and existing_index is not None:
                continue
            if operation == "upgrade" and existing_index is None:
                raise ValueError("Upgrade proposal must target a registered ability")
            source = ability_path.read_text(encoding="utf-8")
            test_source = test_path.read_text(encoding="utf-8")
            try:
                _verify_proposal(name, source, test_source, test_path.name)
            except RuntimeError as error:
                from core.healer import heal_file

                error_text = str(error)
                if f"tests/abilities/{name}.py:" in error_text:
                    failed_path = ability_path
                elif (
                    f"tests/{test_path.name}:" in error_text
                    or f"tests/{test_path.name}::" in error_text
                ):
                    failed_path = test_path
                else:
                    raise
                heal_file(
                    failed_path.relative_to(ROOT).as_posix(),
                    error_text,
                    root=ROOT,
                    offline=not bool(os.environ.get("GITHUB_TOKEN")),
                )
                source = ability_path.read_text(encoding="utf-8")
                test_source = test_path.read_text(encoding="utf-8")
                _verify_proposal(name, source, test_source, test_path.name)
            if operation == "upgrade":
                existing_source = (ROOT / "abilities" / f"{name}.py").read_text(
                    encoding="utf-8"
                )
                existing_test_path = ROOT / "tests" / test_path.name
                existing_test = (
                    existing_test_path.read_text(encoding="utf-8")
                    if existing_test_path.exists()
                    else ""
                )
                _validate_upgrade(
                    name, source, test_source, existing_source, existing_test
                )
        except (
            KeyError,
            OSError,
            TypeError,
            ValueError,
            RuntimeError,
            subprocess.TimeoutExpired,
        ) as exc:
            if rejected is not None:
                rejected.append(
                    {"proposal": str(manifest_path.parent.name), "reason": str(exc)}
                )
            continue

        metadata = _metadata(source, name)
        shutil.copyfile(ability_path, ROOT / "abilities" / f"{name}.py")
        shutil.copyfile(test_path, ROOT / "tests" / test_path.name)
        previous_record = (
            registry["abilities"][existing_index]
            if existing_index is not None
            else {}
        )
        invocation_count = previous_record.get("invocation_count", 0)
        record = {
            "name": name,
            "domain": manifest["domain"],
            "description": metadata.get("description", manifest["description"]),
            "input_example": metadata["input_example"],
            "source_repo": manifest["source_repo"],
            "test_status": "passed",
            "invocation_count": invocation_count,
            "last_used": previous_record.get("last_used"),
            "self_uses": invocation_count,
        }
        if operation == "upgrade":
            registry["abilities"][existing_index] = record
        else:
            registry["abilities"].append(record)
        registry["generation"] += 1
        evolution_log["generation"] = registry["generation"]
        evolution_log["last_evolution"] = datetime.now(UTC).isoformat()
        log_record = {
            **record,
            "generation": registry["generation"],
            "test_proof": "ruff check passed; isolated pytest passed",
        }
        if operation == "upgrade":
            log_index = next(
                (
                    index
                    for index, item in enumerate(evolution_log["abilities"])
                    if item["name"] == name
                ),
                None,
            )
            if log_index is None:
                evolution_log["abilities"].append(log_record)
            else:
                evolution_log["abilities"][log_index] = log_record
        else:
            evolution_log["abilities"].append(log_record)
        assimilated.append(name)

    _save_registry(registry)
    log_path.write_text(json.dumps(evolution_log, indent=2) + "\n", encoding="utf-8")
    from core.executor import AbilityRouter

    router = AbilityRouter(ROOT)
    if router.has("json_diff"):
        before_snapshot = {
            "_generation": registry_before["generation"],
            **{
                item["name"]: item
                for item in registry_before["abilities"]
            },
        }
        after_snapshot = {
            "_generation": registry["generation"],
            **{item["name"]: item for item in registry["abilities"]},
        }
        diff = router.invoke(
            "json_diff",
            {"before": before_snapshot, "after": after_snapshot},
            reason="Computed exact registry changes during assimilation.",
        )
        evolution_log = json.loads(log_path.read_text(encoding="utf-8"))
        evolution_log["registry_diff"] = diff
        log_path.write_text(
            json.dumps(evolution_log, indent=2) + "\n", encoding="utf-8"
        )
    return assimilated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposals", type=Path, default=ROOT / "proposals")
    args = parser.parse_args()
    rejected = []
    result = assimilate(args.proposals, rejected=rejected)
    print(
        json.dumps(
            {"assimilated": result, "count": len(result), "rejected": rejected}
        )
    )


if __name__ == "__main__":
    main()
