from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _find_default_schema(root: Path) -> Path | None:
    candidate = root / "MyFortress" / "artifacts" / "openapi.json"
    if candidate.exists():
        return candidate
    return None


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    base_url = os.getenv("SCHEMATHESIS_BASE_URL")
    if not base_url:
        print("SCHEMATHESIS_BASE_URL not set; skipping schemathesis run")
        return 0

    schema = os.getenv("SCHEMATHESIS_SCHEMA")
    if schema:
        schema_path = Path(schema)
    else:
        schema_path = _find_default_schema(root)

    if not schema_path or not schema_path.exists():
        print("Schema not found; skipping schemathesis run")
        return 0

    command = [
        sys.executable,
        "-m",
        "schemathesis",
        "run",
        str(schema_path),
        "--base-url",
        base_url,
    ]
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
