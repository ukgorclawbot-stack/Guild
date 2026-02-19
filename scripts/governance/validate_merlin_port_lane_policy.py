#!/usr/bin/env python3
"""Validate Merlin port-lane policy for hub lifecycle vs runtime-proof lanes."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REQUIRED_TEXT_MATCHES: tuple[tuple[str, str], ...] = (
    ("core/merlin_manager.py", 'os.getenv("MERLIN_API_URL", "http://127.0.0.1:8000")'),
    ("Merlin/merlin_launcher.py", '"--port"'),
    ("Merlin/merlin_launcher.py", '"8000"'),
    ("core/integrations/merlin_client.py", 'or "http://127.0.0.1:8001"'),
    ("scripts/governance/run_merlin_live_runtime_proof.py", 'default="http://localhost:8001"'),
)

REQUIRED_POLICY_DOC_PHRASES: tuple[str, ...] = (
    "Hub lifecycle lane (`hub.py merlin ...`):",
    "Port: `8000`",
    "Runtime-proof lane (`scripts/governance/run_merlin_live_runtime_proof.py`):",
    "Port: `8001`",
    "fails closed on lane drift",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate Merlin port-lane policy invariants."
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument(
        "--policy-doc",
        type=Path,
        default=Path("docs/governance/MERLIN_PORT_LANE_POLICY.md"),
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/merlin_port_lane_policy_status.json"),
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success while still reporting errors.",
    )
    return parser.parse_args()


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, rel_or_abs: Path) -> Path:
    if rel_or_abs.is_absolute():
        return rel_or_abs
    return root / rel_or_abs


def _read_text(path: Path) -> tuple[str | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return path.read_text(encoding="utf-8"), None
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="ignore"), None
    except Exception:
        return None, "read_error"


def evaluate(repo_root: Path, policy_doc: Path) -> dict[str, Any]:
    warnings: list[str] = []
    errors: list[str] = []
    checks: list[dict[str, Any]] = []

    for rel_path, needle in REQUIRED_TEXT_MATCHES:
        full = repo_root / rel_path
        text, err = _read_text(full)
        ok = err is None and text is not None and needle in text
        checks.append(
            {
                "file": rel_path,
                "needle": needle,
                "ok": ok,
                "error": err,
            }
        )
        if err:
            errors.append(f"{rel_path}:{err}")
            continue
        if not ok:
            errors.append(f"{rel_path}:missing_required_text:{needle}")

    policy_rel = policy_doc.relative_to(repo_root).as_posix()
    policy_text, policy_err = _read_text(policy_doc)
    policy_ok = policy_err is None and policy_text is not None
    checks.append(
        {
            "file": policy_rel,
            "needle": "required_policy_phrases",
            "ok": policy_ok,
            "error": policy_err,
        }
    )
    if policy_err:
        errors.append(f"{policy_rel}:{policy_err}")
    else:
        assert policy_text is not None
        for phrase in REQUIRED_POLICY_DOC_PHRASES:
            if phrase not in policy_text:
                errors.append(f"{policy_rel}:missing_required_phrase:{phrase!r}")

    return {
        "schema_version": "aas.merlin.port_lane_policy_status.v1",
        "generated_at_utc": _now_utc(),
        "repo_root": str(repo_root),
        "policy_doc": policy_rel,
        "checks": checks,
        "warnings": warnings,
        "errors": errors,
        "ok": not errors,
    }


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    policy_doc = _resolve(repo_root, args.policy_doc)
    out_path = _resolve(repo_root, args.json_out)

    payload = evaluate(repo_root=repo_root, policy_doc=policy_doc)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    checks = payload["checks"]
    warnings = payload["warnings"]
    errors = payload["errors"]
    print("merlin-port-lane-policy-validate")
    print(f"policy_doc: {policy_doc}")
    print(f"checks: {len(checks)}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if not errors else 'failed'}")
    print(f"wrote: {out_path}")

    if args.report_only:
        return 0
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
