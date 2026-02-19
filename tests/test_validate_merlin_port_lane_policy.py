from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def _run_validator(repo_root: Path, json_out: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "scripts/governance/validate_merlin_port_lane_policy.py",
            "--repo-root",
            str(repo_root),
            "--json-out",
            str(json_out),
        ],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )


def test_validate_merlin_port_lane_policy_passes_repo_defaults(tmp_path) -> None:
    repo_root = Path.cwd()
    json_out = tmp_path / "merlin_port_lane_policy_status.json"

    proc = _run_validator(repo_root=repo_root, json_out=json_out)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["ok"] is True
    assert payload["errors"] == []


def test_validate_merlin_port_lane_policy_fails_on_lane_drift(tmp_path) -> None:
    repo_root = tmp_path / "repo"
    repo_root.mkdir(parents=True, exist_ok=True)

    # Minimal required file tree with one intentional drift:
    (repo_root / "core").mkdir(parents=True, exist_ok=True)
    (repo_root / "Merlin").mkdir(parents=True, exist_ok=True)
    (repo_root / "scripts" / "governance").mkdir(parents=True, exist_ok=True)
    (repo_root / "docs" / "governance").mkdir(parents=True, exist_ok=True)

    (repo_root / "core" / "merlin_manager.py").write_text(
        'API = os.getenv("MERLIN_API_URL", "http://127.0.0.1:8000")\n',
        encoding="utf-8",
    )
    (repo_root / "Merlin" / "merlin_launcher.py").write_text(
        'cmd = ["python", "-m", "uvicorn", "merlin_api_server:app", "--host", "0.0.0.0", "--port", "8000"]\n',
        encoding="utf-8",
    )
    # Drift here: intentionally wrong default port.
    (repo_root / "core" / "integrations").mkdir(parents=True, exist_ok=True)
    (repo_root / "core" / "integrations" / "merlin_client.py").write_text(
        'base_url = os.getenv("MERLIN_API_URL") or "http://127.0.0.1:8000"\n',
        encoding="utf-8",
    )
    (repo_root / "scripts" / "governance" / "run_merlin_live_runtime_proof.py").write_text(
        'parser.add_argument("--base-url", default="http://localhost:8001")\n',
        encoding="utf-8",
    )
    (repo_root / "docs" / "governance" / "MERLIN_PORT_LANE_POLICY.md").write_text(
        "# Merlin Port Lane Policy\n"
        "Hub lifecycle lane (`hub.py merlin ...`):\n"
        "Port: `8000`\n"
        "Runtime-proof lane (`scripts/governance/run_merlin_live_runtime_proof.py`):\n"
        "Port: `8001`\n"
        "fails closed on lane drift\n",
        encoding="utf-8",
    )

    json_out = repo_root / "artifacts" / "diagnostics" / "merlin_port_lane_policy_status.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(Path.cwd() / "scripts" / "governance" / "validate_merlin_port_lane_policy.py"),
            "--repo-root",
            str(repo_root),
            "--json-out",
            str(json_out),
        ],
        cwd=str(Path.cwd()),
        capture_output=True,
        text=True,
    )

    assert proc.returncode == 1, proc.stdout + proc.stderr
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["ok"] is False
    assert any(
        "core/integrations/merlin_client.py:missing_required_text" in error
        for error in payload["errors"]
    )
