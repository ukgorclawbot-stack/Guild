#!/usr/bin/env python3
"""Run Merlin CP6 live-proof commands as a single reproducible suite."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run runtime proof + hub binding proof + proof verification.",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root path.",
    )
    parser.add_argument(
        "--python-exe",
        default="",
        help="Optional explicit Python executable for all suite steps.",
    )
    parser.add_argument(
        "--runtime-base-url",
        default="http://127.0.0.1:8001",
        help="Base URL for runtime live proof.",
    )
    parser.add_argument(
        "--hub-base-url",
        default="http://127.0.0.1:8000",
        help="Base URL for hub binding proof.",
    )
    parser.add_argument(
        "--api-key",
        default="merlin-secret-key",
        help="Merlin API key.",
    )
    parser.add_argument(
        "--runtime-artifact",
        default="artifacts/diagnostics/merlin_live_runtime_proof_latest.json",
        help="Runtime proof artifact path (repo-root relative or absolute).",
    )
    parser.add_argument(
        "--hub-artifact",
        default="artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json",
        help="Hub binding proof artifact path (repo-root relative or absolute).",
    )
    parser.add_argument(
        "--suite-artifact",
        default="artifacts/diagnostics/merlin_live_proof_suite_latest.json",
        help="Suite status artifact path (repo-root relative or absolute).",
    )
    parser.add_argument(
        "--skip-runtime",
        action="store_true",
        help="Skip runtime live proof command.",
    )
    parser.add_argument(
        "--skip-hub",
        action="store_true",
        help="Skip hub binding proof command.",
    )
    parser.add_argument(
        "--skip-verify",
        action="store_true",
        help="Skip proof artifact verification command.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always exit zero even when one or more suite steps fail.",
    )
    return parser


def _resolve_path(repo_root: Path, value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return repo_root / path


def _build_steps(
    *,
    repo_root: Path,
    python_exe: str,
    args: argparse.Namespace,
) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    runtime_artifact = _resolve_path(repo_root, args.runtime_artifact)
    hub_artifact = _resolve_path(repo_root, args.hub_artifact)

    if not args.skip_runtime:
        steps.append(
            {
                "name": "runtime_live_proof",
                "command": [
                    python_exe,
                    "scripts/governance/run_merlin_live_runtime_proof.py",
                    "--base-url",
                    str(args.runtime_base_url),
                    "--api-key",
                    str(args.api_key),
                    "--artifact",
                    str(runtime_artifact),
                    "--verify-read-only-branch",
                    "--auto-start",
                    "--disable-metrics-on-start",
                ],
            }
        )

    if not args.skip_hub:
        steps.append(
            {
                "name": "hub_binding_live_proof",
                "command": [
                    python_exe,
                    "scripts/governance/run_hub_merlin_binding_live_proof.py",
                    "--base-url",
                    str(args.hub_base_url),
                    "--api-key",
                    str(args.api_key),
                    "--artifact",
                    str(hub_artifact),
                ],
            }
        )

    if not args.skip_verify:
        steps.append(
            {
                "name": "verify_live_proof_artifacts",
                "command": [
                    python_exe,
                    "scripts/governance/verify_merlin_live_proofs.py",
                    "--merlin-artifact",
                    str(runtime_artifact),
                    "--hub-artifact",
                    str(hub_artifact),
                ],
            }
        )

    return steps


def _run_step(*, repo_root: Path, name: str, command: list[str]) -> dict[str, Any]:
    started = _utc_now_iso()
    completed = subprocess.run(
        command,
        cwd=str(repo_root),
        text=True,
        capture_output=True,
        check=False,
    )
    return {
        "name": name,
        "command": command,
        "started_utc": started,
        "finished_utc": _utc_now_iso(),
        "exit_code": int(completed.returncode),
        "ok": completed.returncode == 0,
        "stdout_tail": (completed.stdout or "")[-4000:],
        "stderr_tail": (completed.stderr or "")[-4000:],
    }


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    python_exe = str(args.python_exe).strip() or sys.executable
    suite_artifact = _resolve_path(repo_root, str(args.suite_artifact))

    steps = _build_steps(repo_root=repo_root, python_exe=python_exe, args=args)
    records: list[dict[str, Any]] = []
    failures = 0

    for step in steps:
        record = _run_step(
            repo_root=repo_root,
            name=str(step["name"]),
            command=list(step["command"]),
        )
        records.append(record)
        if not record["ok"]:
            failures += 1

    payload = {
        "schema_version": "aas.merlin.live_proof_suite.v1",
        "generated_at_utc": _utc_now_iso(),
        "repo_root": str(repo_root),
        "python_exe": python_exe,
        "success": failures == 0,
        "failure_count": failures,
        "steps": records,
    }
    suite_artifact.parent.mkdir(parents=True, exist_ok=True)
    suite_artifact.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    try:
        print(suite_artifact.relative_to(repo_root).as_posix())
    except Exception:
        print(str(suite_artifact))

    if args.report_only:
        return 0
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
