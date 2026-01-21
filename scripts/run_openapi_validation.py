from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Iterable, List


OPENAPI_GLOBS = [
    "**/openapi.json",
    "**/openapi.yaml",
    "**/openapi.yml",
    "**/swagger.json",
    "**/swagger.yaml",
    "**/swagger.yml",
]


def _find_specs(root: Path) -> List[Path]:
    specs: List[Path] = []
    for pattern in OPENAPI_GLOBS:
        specs.extend(root.glob(pattern))
    return sorted({spec for spec in specs if spec.is_file()})


def _get_cli() -> str | None:
    return (
        shutil.which("openapi-generator-cli")
        or shutil.which("openapi-generator")
        or None
    )


def _run(command: Iterable[str]) -> int:
    result = subprocess.run(list(command), check=False)
    return result.returncode


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    cli = _get_cli()
    if not cli:
        print("OpenAPI generator not installed; skipping validation")
        return 0

    specs = _find_specs(root)
    if not specs:
        print("No OpenAPI specs found; skipping validation")
        return 0

    for spec in specs:
        exit_code = _run([cli, "validate", "-i", str(spec)])
        if exit_code != 0:
            return exit_code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
