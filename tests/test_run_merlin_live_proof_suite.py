from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "run_merlin_live_proof_suite.py"
    spec = importlib.util.spec_from_file_location("run_merlin_live_proof_suite", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("run_merlin_live_proof_suite")
    sys.modules["run_merlin_live_proof_suite"] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if original is None:
            sys.modules.pop("run_merlin_live_proof_suite", None)
        else:
            sys.modules["run_merlin_live_proof_suite"] = original


def _args(
    *,
    skip_runtime: bool = False,
    skip_hub: bool = False,
    skip_verify: bool = False,
) -> argparse.Namespace:
    return argparse.Namespace(
        runtime_base_url="http://127.0.0.1:8001",
        hub_base_url="http://127.0.0.1:8000",
        api_key="merlin-secret-key",
        runtime_artifact="artifacts/diagnostics/merlin_live_runtime_proof_latest.json",
        hub_artifact="artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json",
        suite_artifact="artifacts/diagnostics/merlin_live_proof_suite_latest.json",
        skip_runtime=skip_runtime,
        skip_hub=skip_hub,
        skip_verify=skip_verify,
        report_only=False,
    )


def test_build_steps_default_contains_three_commands(tmp_path: Path) -> None:
    module = _load_module()
    steps = module._build_steps(
        repo_root=tmp_path,
        python_exe="/usr/bin/python3",
        args=_args(),
    )
    names = [step["name"] for step in steps]
    assert names == [
        "runtime_live_proof",
        "hub_binding_live_proof",
        "verify_live_proof_artifacts",
    ]


def test_build_steps_skip_runtime_and_verify(tmp_path: Path) -> None:
    module = _load_module()
    steps = module._build_steps(
        repo_root=tmp_path,
        python_exe="/usr/bin/python3",
        args=_args(skip_runtime=True, skip_verify=True),
    )
    names = [step["name"] for step in steps]
    assert names == ["hub_binding_live_proof"]


def test_main_writes_suite_artifact_and_returns_zero(
    tmp_path: Path, monkeypatch
) -> None:
    module = _load_module()

    def fake_run_step(*, repo_root: Path, name: str, command: list[str]):
        return {
            "name": name,
            "command": command,
            "started_utc": "2026-02-20T00:00:00Z",
            "finished_utc": "2026-02-20T00:00:01Z",
            "exit_code": 0,
            "ok": True,
            "stdout_tail": "ok",
            "stderr_tail": "",
        }

    monkeypatch.setattr(module, "_run_step", fake_run_step)
    suite_artifact = tmp_path / "suite.json"
    rc = module.main(
        [
            "--repo-root",
            str(tmp_path),
            "--suite-artifact",
            str(suite_artifact),
            "--skip-runtime",
            "--skip-hub",
        ]
    )
    assert rc == 0
    payload = json.loads(suite_artifact.read_text(encoding="utf-8"))
    assert payload["success"] is True
    assert payload["failure_count"] == 0


def test_main_returns_nonzero_on_failed_step(tmp_path: Path, monkeypatch) -> None:
    module = _load_module()

    def fake_run_step(*, repo_root: Path, name: str, command: list[str]):
        return {
            "name": name,
            "command": command,
            "started_utc": "2026-02-20T00:00:00Z",
            "finished_utc": "2026-02-20T00:00:01Z",
            "exit_code": 1,
            "ok": False,
            "stdout_tail": "",
            "stderr_tail": "boom",
        }

    monkeypatch.setattr(module, "_run_step", fake_run_step)
    suite_artifact = tmp_path / "suite-fail.json"
    rc = module.main(
        [
            "--repo-root",
            str(tmp_path),
            "--suite-artifact",
            str(suite_artifact),
        ]
    )
    assert rc == 1
    payload = json.loads(suite_artifact.read_text(encoding="utf-8"))
    assert payload["success"] is False
    assert payload["failure_count"] > 0
