from __future__ import annotations

import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALL_SCHEDULER = (
    REPO_ROOT / "scripts/governance/install_merlin_live_proof_suite_scheduler.sh"
)
SCHEDULED_RUN = (
    REPO_ROOT / "scripts/governance/merlin_live_proof_suite_scheduled_run.sh"
)
SCHEDULED_RUN_PS1 = (
    REPO_ROOT / "scripts/governance/merlin_live_proof_suite_scheduled_run.ps1"
)


def _run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    script_arg = script.relative_to(REPO_ROOT).as_posix()
    return subprocess.run(
        ["bash", script_arg, *args],
        text=True,
        capture_output=True,
        check=False,
        cwd=REPO_ROOT,
    )


def test_install_scheduler_dry_run_prints_plan() -> None:
    proc = _run(INSTALL_SCHEDULER, "-DryRun")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Dry-run: merlin live-proof scheduler install plan" in proc.stdout
    assert "TaskName:" in proc.stdout


def test_scheduled_run_dry_run_prints_plan() -> None:
    proc = _run(SCHEDULED_RUN, "-DryRun")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Dry-run: merlin live-proof suite scheduler run plan" in proc.stdout
    assert "Command:" in proc.stdout


def test_scheduled_run_ps1_uses_explicit_process_exit_and_lock() -> None:
    text = SCHEDULED_RUN_PS1.read_text(encoding="utf-8")
    assert "Start-Process" in text
    assert "ExitCode" in text
    assert "Global\\AAS_MerlinLiveProofSuiteScheduler" in text
