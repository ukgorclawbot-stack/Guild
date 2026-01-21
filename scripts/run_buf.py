from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def _run(command: list[str], cwd: Path) -> int:
    result = subprocess.run(command, cwd=cwd, check=False)
    return result.returncode


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    buf_bin = shutil.which("buf")
    if not buf_bin:
        print("buf not installed; skipping buf lint")
        return 0

    exit_code = _run([buf_bin, "lint"], cwd=root)
    if exit_code != 0:
        return exit_code

    breaking_ref = os.getenv("BUF_BREAKING_REF")
    if not breaking_ref:
        print("BUF_BREAKING_REF not set; skipping buf breaking check")
        return 0

    return _run([buf_bin, "breaking", "--against", breaking_ref], cwd=root)


if __name__ == "__main__":
    raise SystemExit(main())
