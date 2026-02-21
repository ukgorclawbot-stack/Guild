from __future__ import annotations

import json
import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALL_SCHEDULER = REPO_ROOT / "scripts/governance/install_cp56_flex_scheduler.sh"
SCHEDULED_RUN = REPO_ROOT / "scripts/governance/cp56_flex_scheduled_run.sh"
INSTALL_PRESETS = REPO_ROOT / "scripts/governance/install_cp56_flex_presets.sh"


def _run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    script_arg = script.relative_to(REPO_ROOT).as_posix()
    return subprocess.run(
        ["bash", script_arg, *args],
        text=True,
        capture_output=True,
        check=False,
        cwd=REPO_ROOT,
    )


def test_install_cp56_scheduler_dry_run_prints_plan() -> None:
    proc = _run(INSTALL_SCHEDULER, "-DryRun")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Dry-run: scheduler install plan" in proc.stdout
    assert "TaskName:" in proc.stdout


def test_scheduled_run_matrix_dry_run_completes() -> None:
    proc = _run(SCHEDULED_RUN, "-Mode", "matrix", "-DryRun")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_scheduled_run_loop_dry_run_completes() -> None:
    proc = _run(
        SCHEDULED_RUN,
        "-Mode",
        "loop",
        "-Profile",
        "observe",
        "-NoStrictBeforeCollector",
        "-DryRun",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_install_cp56_presets_dry_run_prints_all_task_names() -> None:
    proc = _run(INSTALL_PRESETS, "-DryRun")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "AAS_CP56_SteadyMatrix_15m" in proc.stdout
    assert "AAS_CP56_ObserveLoop_5m" in proc.stdout
    assert "AAS_CP56_DispatchOnly_20m" in proc.stdout


def test_scheduled_run_failure_updates_latest_nonzero_summary() -> None:
    summary_path = (
        REPO_ROOT
        / "artifacts"
        / "automation"
        / "cp56_flex_scheduler_latest_nonzero.json"
    )
    proc = _run(
        SCHEDULED_RUN,
        "-Mode",
        "matrix",
        "-Profiles",
        "bogus",
        "-IterationsPerProfile",
        "1",
        "-SleepBetweenProfilesSec",
        "0",
    )
    assert proc.returncode != 0
    assert summary_path.exists()
    payload = json.loads(summary_path.read_text(encoding="utf-8-sig"))
    assert payload.get("exitCode") == 1
    assert "bogus" in str(payload.get("command") or "")


def test_scheduled_run_wrapper_forces_prefer_wsl_bash_flag() -> None:
    text = SCHEDULED_RUN.read_text(encoding="utf-8")
    assert "-PreferWslBash" in text
