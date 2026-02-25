from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts/governance/validate_dependency_boundaries.py"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _policy_json() -> str:
    return json.dumps(
        {
            "schema_version": "1.0",
            "monitored_imports": {"requests": "python:requests"},
            "allowed_path_prefixes": ["core/integrations/", "tests/"],
            "allowed_path_globs": [],
            "ignored_paths": [],
        },
        indent=2,
    )


def test_dependency_boundary_fails_on_any_violation(tmp_path: Path) -> None:
    _write(tmp_path / "config/governance/dependency_boundary_policy.json", _policy_json())
    _write(tmp_path / "core/main.py", "import requests\n")
    _write(tmp_path / "core/integrations/client.py", "import requests\n")

    proc = _run(
        [
            "--repo-root",
            str(tmp_path),
            "--policy",
            "config/governance/dependency_boundary_policy.json",
            "--json-out",
            "artifacts/diagnostics/dependency_boundary_status.json",
            "--fail-on-any-violation",
            "--no-enforce-baseline",
        ]
    )
    assert proc.returncode == 2
    assert "status: fail (violations_present)" in proc.stdout

    payload = json.loads(
        (tmp_path / "artifacts/diagnostics/dependency_boundary_status.json").read_text(
            encoding="utf-8"
        )
    )
    assert payload["violation_count"] == 1
    assert payload["violations"][0]["path"] == "core/main.py"
    assert payload["baseline"]["present"] is False


def test_dependency_boundary_baseline_ratchet(tmp_path: Path) -> None:
    _write(tmp_path / "config/governance/dependency_boundary_policy.json", _policy_json())
    _write(tmp_path / "core/main.py", "import requests\n")

    seed = _run(
        [
            "--repo-root",
            str(tmp_path),
            "--policy",
            "config/governance/dependency_boundary_policy.json",
            "--baseline",
            "config/governance/dependency_boundary_baseline.json",
            "--json-out",
            "artifacts/diagnostics/dependency_boundary_status.json",
            "--write-baseline",
            "--no-enforce-baseline",
        ]
    )
    assert seed.returncode == 0, seed.stdout + seed.stderr

    _write(tmp_path / "core/extra.py", "from requests import Session\n")
    ratchet = _run(
        [
            "--repo-root",
            str(tmp_path),
            "--policy",
            "config/governance/dependency_boundary_policy.json",
            "--baseline",
            "config/governance/dependency_boundary_baseline.json",
            "--json-out",
            "artifacts/diagnostics/dependency_boundary_status.json",
        ]
    )
    assert ratchet.returncode == 2
    assert "baseline_new_violations: 1" in ratchet.stdout
    assert "status: fail (baseline_new_violations)" in ratchet.stdout

    bypass = _run(
        [
            "--repo-root",
            str(tmp_path),
            "--policy",
            "config/governance/dependency_boundary_policy.json",
            "--baseline",
            "config/governance/dependency_boundary_baseline.json",
            "--json-out",
            "artifacts/diagnostics/dependency_boundary_status.json",
            "--no-enforce-baseline",
        ]
    )
    assert bypass.returncode == 0
    payload = json.loads(
        (tmp_path / "artifacts/diagnostics/dependency_boundary_status.json").read_text(
            encoding="utf-8"
        )
    )
    assert payload["baseline"]["new_violation_count"] == 1
    assert payload["baseline"]["resolved_violation_count"] == 0


def test_dependency_boundary_rejects_library_output_path(tmp_path: Path) -> None:
    _write(tmp_path / "config/governance/dependency_boundary_policy.json", _policy_json())
    _write(tmp_path / "core/main.py", "import requests\n")

    proc = _run(
        [
            "--repo-root",
            str(tmp_path),
            "--policy",
            "config/governance/dependency_boundary_policy.json",
            "--json-out",
            "Library/catalog/dependency_boundary_status.json",
        ]
    )
    assert proc.returncode == 2
    assert "direct_write_to_library_forbidden:json_out" in proc.stdout
