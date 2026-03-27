#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List


POSTURE_RANK = {
    "red": 0,
    "yellow": 1,
    "green": 2,
}


def _python_executable() -> str:
    import sys

    return sys.executable


def _run_step(name: str, command: List[str]) -> dict[str, Any]:
    rendered = " ".join(command)
    print(f"[run] {rendered}")
    completed = subprocess.run(command, check=False)
    ok = completed.returncode == 0
    if ok:
        print(f"[ok] step complete: {name}")
    else:
        print(f"[error] step failed: {name} (exit={completed.returncode})")
    return {
        "name": name,
        "command": rendered,
        "returnCode": int(completed.returncode),
        "ok": ok,
    }


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_gate_report(
    *,
    generated_utc: str,
    requirements: dict[str, Any],
    observed: dict[str, Any],
    checks: list[dict[str, Any]],
    step_results: list[dict[str, Any]],
    gate_checks_evaluated: bool,
    fail_reasons: list[str],
) -> dict[str, Any]:
    return {
        "schemaName": "OrchestratorMasterGateResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": generated_utc,
        "requirements": requirements,
        "observed": observed,
        "stepResults": step_results,
        "gateChecksEvaluated": gate_checks_evaluated,
        "checks": checks,
        "ok": len(fail_reasons) == 0,
        "failReasons": list(fail_reasons),
    }


def posture_meets_requirement(current: str, required: str) -> bool:
    current_rank = POSTURE_RANK.get(str(current).lower(), -1)
    required_rank = POSTURE_RANK.get(str(required).lower(), -1)
    return current_rank >= required_rank >= 0


def score_meets_requirement(current_score: int, required_minimum: int) -> bool:
    return int(current_score) >= int(required_minimum)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run orchestrator-level roadmap + suggestions synchronization sweep "
            "in one command."
        )
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run sweeps without writing files.",
    )
    parser.add_argument(
        "--bootstrap-suggestions",
        action="store_true",
        help="Bootstrap missing suggestions bins while running suggestions sweep.",
    )
    parser.add_argument(
        "--with-posture",
        action="store_true",
        help="Also generate release posture artifacts.",
    )
    parser.add_argument(
        "--with-digest",
        action="store_true",
        help="Also generate weekly orchestrator digest artifacts.",
    )
    parser.add_argument(
        "--require-posture",
        choices=("green", "yellow", "red"),
        help=(
            "Fail command when resulting posture does not meet this minimum. "
            "green=strictest, yellow=allow green/yellow, red=allow any."
        ),
    )
    parser.add_argument(
        "--require-min-reliability-score",
        type=int,
        help="Fail command when weekly digest reliability score is below this value.",
    )
    parser.add_argument(
        "--gate-report-output",
        default="artifacts/diagnostics/master_sync_gate_result_latest.json",
        help="Gate result JSON output path relative to repo root unless absolute.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[2]
    generated_utc = _now_utc_iso()
    python_exe = _python_executable()

    roadmap_cmd = [
        python_exe,
        str(
            repo_root / "scripts" / "governance" / "orchestrator_roadmap_sync_bounded.py"
        ),
        "--aas-root",
        str(repo_root),
        "--workspace-root",
        str(repo_root),
    ]
    suggestions_cmd = [
        python_exe,
        str(
            repo_root
            / "scripts"
            / "governance"
            / "orchestrator_suggestions_sync_sweep.py"
        ),
        "--aas-root",
        str(repo_root),
        "--workspace-root",
        str(repo_root),
        "--current-repo-only",
    ]
    posture_cmd = [
        python_exe,
        str(
            repo_root
            / "scripts"
            / "governance"
            / "orchestrator_release_posture.py"
        ),
        "--repo-root",
        str(repo_root),
    ]
    digest_cmd = [
        python_exe,
        str(
            repo_root
            / "scripts"
            / "governance"
            / "orchestrator_weekly_digest.py"
        ),
        "--repo-root",
        str(repo_root),
    ]

    run_posture = bool(
        args.with_posture
        or args.require_posture
        or args.require_min_reliability_score is not None
    )
    run_digest = bool(
        args.with_digest or args.require_min_reliability_score is not None
    )

    if args.dry_run:
        roadmap_cmd.append("--dry-run")
        suggestions_cmd.append("--dry-run")
        posture_cmd.append("--dry-run")
        digest_cmd.append("--dry-run")
    if args.bootstrap_suggestions:
        suggestions_cmd.append("--bootstrap-missing")

    if args.dry_run and (
        args.require_posture is not None
        or args.require_min_reliability_score is not None
    ):
        print(
            "[warn] dry-run with requirement gates evaluates existing artifact files "
            "without writing refreshed posture/digest outputs"
        )

    step_plan: list[tuple[str, list[str]]] = [
        ("roadmap_sync", roadmap_cmd),
        ("suggestions_sync", suggestions_cmd),
    ]
    if run_posture:
        step_plan.append(("release_posture", posture_cmd))
    if run_digest:
        step_plan.append(("weekly_digest", digest_cmd))

    step_results: list[dict[str, Any]] = []
    fail_reasons: list[str] = []
    for step_name, step_cmd in step_plan:
        step_result = _run_step(step_name, step_cmd)
        step_results.append(step_result)
        if not bool(step_result["ok"]):
            fail_reasons.append(
                f"command step failed: {step_name} (exit={step_result['returnCode']})"
            )
            break

    gate_checks: list[dict[str, Any]] = []
    observed: dict[str, Any] = {
        "posture": None,
        "reliabilityScore": None,
    }
    gate_checks_evaluated = len(fail_reasons) == 0

    if gate_checks_evaluated and args.require_posture is not None:
        posture_artifact = (
            repo_root / "artifacts/diagnostics/release_posture_latest.json"
        )
        try:
            posture_payload = _load_json(posture_artifact)
            posture = str(posture_payload.get("posture", "")).lower()
            observed["posture"] = posture or None
            passed = posture_meets_requirement(posture, args.require_posture)
            gate_checks.append(
                {
                    "name": "posture",
                    "required": str(args.require_posture),
                    "observed": posture or "unknown",
                    "passed": passed,
                }
            )
            if not passed:
                fail_reasons.append(
                    "posture gate failed: "
                    f"required>={args.require_posture}, observed={posture or 'unknown'}"
                )
            else:
                print(
                    "[ok] posture gate passed: "
                    f"required>={args.require_posture}, observed={posture}"
                )
        except Exception as exc:  # noqa: BLE001
            fail_reasons.append(f"posture gate read failed: {exc}")
            gate_checks.append(
                {
                    "name": "posture",
                    "required": str(args.require_posture),
                    "observed": "unavailable",
                    "passed": False,
                }
            )

    if gate_checks_evaluated and args.require_min_reliability_score is not None:
        digest_artifact = (
            repo_root
            / "artifacts/diagnostics/weekly_orchestrator_digest_latest.json"
        )
        try:
            digest_payload = _load_json(digest_artifact)
            score = int(
                digest_payload.get("score", {}).get("reliabilityScore", -1) or -1
            )
            observed["reliabilityScore"] = score
            required = int(args.require_min_reliability_score)
            passed = score_meets_requirement(score, required)
            gate_checks.append(
                {
                    "name": "reliability_score",
                    "required": required,
                    "observed": score,
                    "passed": passed,
                }
            )
            if not passed:
                fail_reasons.append(
                    "reliability score gate failed: "
                    f"required>={required}, observed={score}"
                )
            else:
                print(
                    "[ok] reliability score gate passed: "
                    f"required>={required}, observed={score}"
                )
        except Exception as exc:  # noqa: BLE001
            fail_reasons.append(f"reliability score gate read failed: {exc}")
            gate_checks.append(
                {
                    "name": "reliability_score",
                    "required": int(args.require_min_reliability_score),
                    "observed": None,
                    "passed": False,
                }
            )

    gate_report_payload = build_gate_report(
        generated_utc=generated_utc,
        requirements={
            "posture": args.require_posture,
            "minReliabilityScore": args.require_min_reliability_score,
        },
        observed=observed,
        checks=gate_checks,
        step_results=step_results,
        gate_checks_evaluated=gate_checks_evaluated,
        fail_reasons=fail_reasons,
    )
    gate_report_output = Path(args.gate_report_output)
    if not gate_report_output.is_absolute():
        gate_report_output = (repo_root / gate_report_output).resolve()
    if not args.dry_run:
        _write_json(gate_report_output, gate_report_payload)
        print(f"[ok] gate report: {gate_report_output}")
    else:
        print("[ok] dry-run mode: gate report not written")

    if fail_reasons:
        for reason in fail_reasons:
            print(f"[error] {reason}")
        return 2

    print("[ok] orchestrator master sync sweep complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
