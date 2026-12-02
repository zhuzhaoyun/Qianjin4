# SPDX-License-Identifier: Apache-2.0
"""Build and exercise the enterprise market from a fresh checkout."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "Qianjin4-control-plane"
DESKTOP = ROOT / "Qianjin4-desktop"


def run(directory: Path, tool: str, *args: str) -> None:
    executable = shutil.which(tool)
    if executable is None:
        sys.exit(f"{tool} is required. See README.md for prerequisites.")
    print(f"[{directory.name}] {tool} {' '.join(args)}", flush=True)
    subprocess.run([executable, *args], cwd=directory, check=True)


def main() -> None:
    os.environ.setdefault("DSH_TELEMETRY_DISABLED", "1")
    run(CONTROL, "uv", "sync", "--locked")
    run(DESKTOP, "pnpm", "install", "--frozen-lockfile")
    run(DESKTOP, "pnpm", "run", "build:artifacts")
    run(DESKTOP, "pnpm", "run", "build:check")
    run(CONTROL, "uv", "run", "--locked", "pytest", "-q")
    run(DESKTOP, "pnpm", "run", "test:market-client")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
