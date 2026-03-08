from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "verify_merlin_live_proofs.py"
    spec = importlib.util.spec_from_file_location("verify_merlin_live_proofs", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("verify_merlin_live_proofs")
    sys.modules["verify_merlin_live_proofs"] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if original is None:
            sys.modules.pop("verify_merlin_live_proofs", None)
        else:
            sys.modules["verify_merlin_live_proofs"] = original


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_verify_merlin_and_hub_proofs_pass(tmp_path: Path) -> None:
    module = _load_module()
    merlin = tmp_path / "merlin.json"
    hub = tmp_path / "hub.json"
    _write(
        merlin,
        {
            "generated_at_utc": "2026-02-20T00:00:00Z",
            "checks": {
                "health": {"ok": True},
                "success_flow": {
                    "sequence": "create->signal->brief",
                    "create_http_status": 200,
                    "signal_http_status": 200,
                    "brief_http_status": 200,
                },
                "expected_failure_invalid_session": {"error_code": "VALIDATION_ERROR"},
                "expected_failure_read_only": {
                    "error_code": "RESEARCH_MANAGER_READ_ONLY"
                },
            },
            "managed_runtime": {
                "managed_python_command": ["/tmp/repo/.venv_wsl/bin/python"]
            },
        },
    )
    _write(
        hub,
        {
            "generated_at_utc": "2026-02-20T00:00:01Z",
            "checks": {
                "health_after_hub_start": {"ok": True},
                "capability_gate": {"enabled": True},
                "success_flow": {
                    "sequence": "create->signal->brief",
                    "create_success": True,
                    "signal_success": True,
                    "brief_success": True,
                    "create_http_status": 200,
                    "signal_http_status": 200,
                    "brief_http_status": 200,
                },
                "expected_failure_invalid_session": {
                    "http_status": 422,
                    "error_code": "VALIDATION_ERROR",
                    "fallback_code": "VALIDATION_ERROR",
                },
            },
        },
    )

    merlin_meta = module.verify_merlin_live_runtime_proof(merlin)
    hub_meta = module.verify_hub_merlin_binding_proof(hub)
    assert merlin_meta["managed_python"].endswith("/.venv_wsl/bin/python")
    assert hub_meta["generated_at_utc"] == "2026-02-20T00:00:01Z"


def test_verify_merlin_proof_allows_non_venv_python_path(tmp_path: Path) -> None:
    module = _load_module()
    merlin = tmp_path / "merlin.json"
    _write(
        merlin,
        {
            "checks": {
                "health": {"ok": True},
                "success_flow": {
                    "sequence": "create->signal->brief",
                    "create_http_status": 200,
                    "signal_http_status": 200,
                    "brief_http_status": 200,
                },
                "expected_failure_invalid_session": {"error_code": "VALIDATION_ERROR"},
                "expected_failure_read_only": {
                    "error_code": "RESEARCH_MANAGER_READ_ONLY"
                },
            },
            "managed_runtime": {"managed_python_command": ["/usr/bin/python3"]},
        },
    )
    meta = module.verify_merlin_live_runtime_proof(merlin)
    assert meta["managed_python"] == "/usr/bin/python3"


def test_verify_merlin_proof_rejects_windowsapps_python_stub(tmp_path: Path) -> None:
    module = _load_module()
    merlin = tmp_path / "merlin.json"
    _write(
        merlin,
        {
            "checks": {
                "health": {"ok": True},
                "success_flow": {
                    "sequence": "create->signal->brief",
                    "create_http_status": 200,
                    "signal_http_status": 200,
                    "brief_http_status": 200,
                },
                "expected_failure_invalid_session": {"error_code": "VALIDATION_ERROR"},
                "expected_failure_read_only": {
                    "error_code": "RESEARCH_MANAGER_READ_ONLY"
                },
            },
            "managed_runtime": {
                "managed_python_command": [
                    "C:\\Users\\x\\AppData\\Local\\Microsoft\\WindowsApps\\python.exe"
                ]
            },
        },
    )
    with pytest.raises(AssertionError, match="managed runtime python path is invalid"):
        module.verify_merlin_live_runtime_proof(merlin)


def test_main_fails_when_artifact_missing(tmp_path: Path) -> None:
    module = _load_module()
    merlin = tmp_path / "missing-merlin.json"
    hub = tmp_path / "missing-hub.json"
    with pytest.raises(SystemExit):
        module.main(
            [
                "--merlin-artifact",
                str(merlin),
                "--hub-artifact",
                str(hub),
            ]
        )
