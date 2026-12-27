"""Route registered abilities to the organism's internal runtime."""

from __future__ import annotations

import importlib.util
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class AbilityRouter:
    """Load registered abilities and record each autonomous invocation."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or Path(__file__).resolve().parents[1]).resolve()
        self.abilities_dir = self.root / "abilities"
        self.registry_path = self.abilities_dir / "registry.json"
        self.log_path = self.root / "web" / "evolution_log.json"

    def _registry(self) -> dict:
        return json.loads(self.registry_path.read_text(encoding="utf-8"))

    def has(self, name: str) -> bool:
        return any(item.get("name") == name for item in self._registry()["abilities"])

    def invoke(self, name: str, payload: dict, *, reason: str) -> Any:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,59}", name):
            raise ValueError(f"Invalid ability name: {name}")
        registry = self._registry()
        record = next(
            (item for item in registry["abilities"] if item.get("name") == name),
            None,
        )
        if record is None:
            raise KeyError(f"Ability is not registered: {name}")
        module_path = self.abilities_dir / f"{name}.py"
        if module_path.is_symlink() or not module_path.is_file():
            raise FileNotFoundError(f"Registered ability file is unavailable: {name}")

        spec = importlib.util.spec_from_file_location(f"_evocore_ability_{name}", module_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load registered ability: {name}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not callable(getattr(module, "run", None)):
            raise TypeError(f"Registered ability has no callable run(): {name}")

        try:
            return module.run(payload)
        finally:
            self._record_invocation(name, reason)

    def _record_invocation(self, name: str, reason: str) -> None:
        registry = self._registry()
        record = next(item for item in registry["abilities"] if item["name"] == name)
        now = datetime.now(UTC).isoformat()
        record["invocation_count"] = record.get("invocation_count", 0) + 1
        record["last_used"] = now
        self.registry_path.write_text(
            json.dumps(registry, indent=2) + "\n", encoding="utf-8"
        )

        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        log = json.loads(self.log_path.read_text(encoding="utf-8"))
        log.setdefault("self_invocations", []).append(
            {"ability": name, "reason": reason, "timestamp": now}
        )
        for ability in log.get("abilities", []):
            if ability.get("name") == name:
                ability["self_uses"] = record["invocation_count"]
        self.log_path.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
