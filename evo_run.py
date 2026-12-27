"""List and execute registered EvoCore abilities."""

from __future__ import annotations

import argparse
import importlib
import json
import re

from core.settings import ROOT


def _registry() -> dict:
    return json.loads((ROOT / "abilities" / "registry.json").read_text())


def run_ability(name: str, payload: dict) -> dict:
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,59}", name):
        raise ValueError(f"Invalid ability name: {name}")
    registered = {item["name"] for item in _registry()["abilities"]}
    if name not in registered:
        raise ValueError(f"Ability is not registered: {name}")
    module = importlib.import_module(f"abilities.{name}")
    result = module.run(payload)
    if not isinstance(result, dict):
        raise TypeError(f"Ability {name} returned a non-object result")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ability_name", nargs="?")
    parser.add_argument("--list", action="store_true", dest="list_abilities")
    parser.add_argument("--input", default="{}", help="JSON object passed as payload")
    args = parser.parse_args()

    if args.list_abilities:
        print("\n".join(item["name"] for item in _registry()["abilities"]))
        return
    if not args.ability_name:
        parser.error("provide an ability name or use --list")
    try:
        payload = json.loads(args.input)
    except json.JSONDecodeError as exc:
        parser.error(f"--input must be valid JSON: {exc}")
    if not isinstance(payload, dict):
        parser.error("--input must be a JSON object")
    try:
        result = run_ability(args.ability_name, payload)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
