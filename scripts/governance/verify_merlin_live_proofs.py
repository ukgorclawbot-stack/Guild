#!/usr/bin/env python3
"""Validate Merlin live-proof artifacts and fail closed on drift."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top-level JSON must be an object")
    return data


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _contains_venv_path(value: str) -> bool:
    normalized = value.replace("\\", "/")
    return "/.venv" in normalized


def verify_merlin_live_runtime_proof(path: Path) -> dict[str, Any]:
    data = _load_json(path)
    checks = data.get("checks")
    _assert(isinstance(checks, dict), f"{path}: missing checks object")

    health = checks.get("health") if isinstance(checks, dict) else None
    _assert(isinstance(health, dict), f"{path}: missing checks.health")
    _assert(bool(health.get("ok")), f"{path}: checks.health.ok must be true")

    success = checks.get("success_flow") if isinstance(checks, dict) else None
    _assert(isinstance(success, dict), f"{path}: missing checks.success_flow")
    _assert(
        str(success.get("sequence")) == "create->signal->brief",
        f"{path}: checks.success_flow.sequence must be create->signal->brief",
    )
    _assert(
        int(success.get("create_http_status", 0)) == 200,
        f"{path}: checks.success_flow.create_http_status must be 200",
    )
    _assert(
        int(success.get("signal_http_status", 0)) == 200,
        f"{path}: checks.success_flow.signal_http_status must be 200",
    )
    _assert(
        int(success.get("brief_http_status", 0)) == 200,
        f"{path}: checks.success_flow.brief_http_status must be 200",
    )

    invalid = (
        checks.get("expected_failure_invalid_session")
        if isinstance(checks, dict)
        else None
    )
    _assert(
        isinstance(invalid, dict),
        f"{path}: missing checks.expected_failure_invalid_session",
    )
    _assert(
        str(invalid.get("error_code")) == "VALIDATION_ERROR",
        f"{path}: expected_failure_invalid_session.error_code must be VALIDATION_ERROR",
    )

    read_only = (
        checks.get("expected_failure_read_only") if isinstance(checks, dict) else None
    )
    _assert(
        isinstance(read_only, dict),
        f"{path}: missing checks.expected_failure_read_only",
    )
    _assert(
        str(read_only.get("error_code")) == "RESEARCH_MANAGER_READ_ONLY",
        f"{path}: expected_failure_read_only.error_code must be RESEARCH_MANAGER_READ_ONLY",
    )

    managed_runtime = data.get("managed_runtime")
    _assert(isinstance(managed_runtime, dict), f"{path}: missing managed_runtime object")
    managed_cmd = managed_runtime.get("managed_python_command")
    _assert(
        isinstance(managed_cmd, list) and len(managed_cmd) > 0,
        f"{path}: managed_runtime.managed_python_command must be a non-empty list",
    )
    managed_python = managed_cmd[0]
    _assert(
        isinstance(managed_python, str) and _contains_venv_path(managed_python),
        f"{path}: managed runtime python must resolve to a .venv path",
    )

    return {
        "generated_at_utc": data.get("generated_at_utc"),
        "managed_python": managed_python,
    }


def verify_hub_merlin_binding_proof(path: Path) -> dict[str, Any]:
    data = _load_json(path)
    checks = data.get("checks")
    _assert(isinstance(checks, dict), f"{path}: missing checks object")

    health = checks.get("health_after_hub_start") if isinstance(checks, dict) else None
    _assert(
        isinstance(health, dict),
        f"{path}: missing checks.health_after_hub_start",
    )
    _assert(
        bool(health.get("ok")),
        f"{path}: checks.health_after_hub_start.ok must be true",
    )

    gate = checks.get("capability_gate") if isinstance(checks, dict) else None
    _assert(isinstance(gate, dict), f"{path}: missing checks.capability_gate")
    _assert(bool(gate.get("enabled")), f"{path}: checks.capability_gate.enabled must be true")

    success = checks.get("success_flow") if isinstance(checks, dict) else None
    _assert(isinstance(success, dict), f"{path}: missing checks.success_flow")
    _assert(
        str(success.get("sequence")) == "create->signal->brief",
        f"{path}: checks.success_flow.sequence must be create->signal->brief",
    )
    _assert(
        str(success.get("create_flow_path")) == "research_manager_operations",
        f"{path}: checks.success_flow.create_flow_path must be research_manager_operations",
    )
    _assert(
        bool(success.get("create_success")) and bool(success.get("signal_success")) and bool(success.get("brief_success")),
        f"{path}: success_flow create/signal/brief success flags must all be true",
    )

    invalid = (
        checks.get("expected_failure_invalid_session")
        if isinstance(checks, dict)
        else None
    )
    _assert(
        isinstance(invalid, dict),
        f"{path}: missing checks.expected_failure_invalid_session",
    )
    _assert(
        str(invalid.get("error_code")) == "VALIDATION_ERROR",
        f"{path}: expected_failure_invalid_session.error_code must be VALIDATION_ERROR",
    )
    _assert(
        str(invalid.get("fallback_code")) == "VALIDATION_ERROR",
        f"{path}: expected_failure_invalid_session.fallback_code must be VALIDATION_ERROR",
    )

    return {"generated_at_utc": data.get("generated_at_utc")}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate Merlin live-proof artifacts and fail closed on drift.",
    )
    parser.add_argument(
        "--merlin-artifact",
        default="artifacts/diagnostics/merlin_live_runtime_proof_latest.json",
        help="Path to Merlin live runtime proof artifact.",
    )
    parser.add_argument(
        "--hub-artifact",
        default="artifacts/diagnostics/hub_merlin_binding_live_proof_latest.json",
        help="Path to hub Merlin binding proof artifact.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    merlin_path = Path(args.merlin_artifact).resolve()
    hub_path = Path(args.hub_artifact).resolve()

    if not merlin_path.exists():
        raise SystemExit(f"[FAIL] missing artifact: {merlin_path}")
    if not hub_path.exists():
        raise SystemExit(f"[FAIL] missing artifact: {hub_path}")

    merlin_meta = verify_merlin_live_runtime_proof(merlin_path)
    hub_meta = verify_hub_merlin_binding_proof(hub_path)

    print(
        "[PASS] merlin_live_runtime_proof "
        f"generated_at={merlin_meta.get('generated_at_utc')} "
        f"managed_python={merlin_meta.get('managed_python')}"
    )
    print(
        "[PASS] hub_merlin_binding_live_proof "
        f"generated_at={hub_meta.get('generated_at_utc')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
