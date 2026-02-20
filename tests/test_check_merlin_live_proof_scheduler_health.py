from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import timedelta
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = (
        root
        / "scripts"
        / "governance"
        / "check_merlin_live_proof_scheduler_health.py"
    )
    spec = importlib.util.spec_from_file_location(
        "check_merlin_live_proof_scheduler_health", path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("check_merlin_live_proof_scheduler_health")
    sys.modules["check_merlin_live_proof_scheduler_health"] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if original is None:
            sys.modules.pop("check_merlin_live_proof_scheduler_health", None)
        else:
            sys.modules["check_merlin_live_proof_scheduler_health"] = original


def test_parse_scheduler_log_extracts_start_and_done(tmp_path: Path) -> None:
    module = _load_module()
    log = tmp_path / "scheduler.log"
    log.write_text(
        "[2026-02-20T09:15:27] merlin-live-proof-suite start\n"
        "[2026-02-20T09:16:02] merlin-live-proof-suite done exit=0\n",
        encoding="utf-8",
    )
    records = module.parse_scheduler_log(log)
    assert len(records) == 2
    assert records[0].phase == "start"
    assert records[1].phase == "done"
    assert records[1].exit_code == 0


def test_evaluate_scheduler_health_passes_on_recent_success(tmp_path: Path) -> None:
    module = _load_module()
    log = tmp_path / "scheduler.log"
    log.write_text(
        "[2026-02-20T09:15:27] merlin-live-proof-suite start\n"
        "[2026-02-20T09:16:02] merlin-live-proof-suite done exit=0\n",
        encoding="utf-8",
    )
    records = module.parse_scheduler_log(log)
    now = records[-1].timestamp_utc + timedelta(minutes=4)
    result = module.evaluate_scheduler_health(
        records,
        now_utc=now,
        max_age_minutes=30,
        require_success=True,
    )
    assert result["ok"] is True
    assert result["status"] == "ok"


def test_evaluate_scheduler_health_fails_on_stale_or_nonzero(tmp_path: Path) -> None:
    module = _load_module()
    log = tmp_path / "scheduler.log"
    log.write_text(
        "[2026-02-20T09:15:27] merlin-live-proof-suite start\n"
        "[2026-02-20T09:16:02] merlin-live-proof-suite done exit=1\n",
        encoding="utf-8",
    )
    records = module.parse_scheduler_log(log)
    now = records[-1].timestamp_utc + timedelta(hours=3)
    result = module.evaluate_scheduler_health(
        records,
        now_utc=now,
        max_age_minutes=30,
        require_success=True,
    )
    assert result["ok"] is False
    assert "latest_done_nonzero" in result["reasons"]
    assert "latest_done_stale" in result["reasons"]


def test_report_only_writes_json_when_log_missing(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    missing_log = tmp_path / "missing_scheduler.log"
    json_out = tmp_path / "health.json"
    proc = subprocess.run(
        [
            sys.executable,
            "scripts/governance/check_merlin_live_proof_scheduler_health.py",
            "--log-path",
            str(missing_log),
            "--report-only",
            "--json-out",
            str(json_out),
        ],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["ok"] is False
    assert "log_not_found" in payload["reasons"]
