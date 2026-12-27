"""Run local evolution cycles continuously."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOBES = ("algorithms", "automation", "data_science")


def run_cycle(*, offline: bool = False) -> None:
    for lobe in LOBES:
        command = [
            sys.executable,
            "-m",
            "core.lobe_agent",
            "--lobe",
            lobe,
        ]
        if offline:
            command.append("--offline")
        subprocess.run(command, cwd=ROOT, check=True)
    subprocess.run(
        [sys.executable, "-m", "core.assimilator"],
        cwd=ROOT,
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=float, default=60)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit")
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be greater than zero")

    while True:
        started = time.monotonic()
        run_cycle(offline=args.offline)
        if args.once:
            return
        time.sleep(max(0, args.interval - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
