#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


EXPECTED_REQUEST_FIELDS = {
    "protocol_version",
    "operation_id",
    "request_id",
    "source_repo",
    "target_repo",
    "initiator",
    "intent",
    "constraints",
    "expected_outputs",
    "timeout_sec",
    "created_at_utc",
}

EXPECTED_RESPONSE_FIELDS = {
    "protocol_version",
    "operation_id",
    "request_id",
    "ack",
    "status",
    "message",
    "artifacts",
    "updated_at_utc",
}

EXPECTED_STATUS_ENUM = {
    "acknowledged",
    "in_progress",
    "blocked",
    "completed",
    "failed",
    "cancelled",
}

EXPECTED_PROTOCOL_VERSION = "1.0"
EXPECTED_COMPAT_LINE = "Unknown fields should be ignored, not rejected."


@dataclass
class ProtocolCheck:
    path: Path
    exists: bool
    version: Optional[str]
    request_fields: Set[str]
    response_fields: Set[str]
    statuses: Set[str]
    errors: List[str]
    warnings: List[str]


def _canonical_protocol_version(raw: Optional[str]) -> Optional[Tuple[int, int]]:
    """Normalize protocol versions so 1.0 and 1.0.0 are treated equivalently."""
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    if text.startswith(("v", "V")):
        text = text[1:]
    match = re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not match:
        return None
    major = int(match.group(1))
    minor = int(match.group(2))
    return (major, minor)


def _windows_to_wsl(path_text: str) -> Optional[Path]:
    match = re.match(r"^([A-Za-z]):\\(.*)$", path_text.strip())
    if not match:
        return None
    drive = match.group(1).lower()
    rest = match.group(2).replace("\\", "/")
    return Path(f"/mnt/{drive}/{rest}")


def _parse_bullets(lines: List[str]) -> Set[str]:
    out: Set[str] = set()
    for line in lines:
        match = re.match(r"^\s*-\s+`?([^`]+?)`?\s*$", line)
        if not match:
            continue
        out.add(match.group(1).strip())
    return out


def _extract_section(lines: List[str], heading: str) -> List[str]:
    target = heading.strip().lower()
    start = -1
    for idx, line in enumerate(lines):
        if line.strip().lower() == target:
            start = idx + 1
            break
    if start < 0:
        return []
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return lines[start:end]


def _parse_protocol_file(path: Path) -> ProtocolCheck:
    if not path.exists():
        return ProtocolCheck(
            path=path,
            exists=False,
            version=None,
            request_fields=set(),
            response_fields=set(),
            statuses=set(),
            errors=["file_missing"],
            warnings=[],
        )

    text = path.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()

    version = None
    version_match = re.search(r"Protocol version:\s*`?([^`\n]+)`?", text, re.IGNORECASE)
    if version_match:
        version = version_match.group(1).strip()

    request_fields = _parse_bullets(_extract_section(lines, "## Core request fields"))
    response_fields = _parse_bullets(
        _extract_section(lines, "## Core response fields")
    )
    statuses = _parse_bullets(_extract_section(lines, "## Status enum"))

    errors: List[str] = []
    warnings: List[str] = []

    missing_request = sorted(EXPECTED_REQUEST_FIELDS - request_fields)
    missing_response = sorted(EXPECTED_RESPONSE_FIELDS - response_fields)
    missing_status = sorted(EXPECTED_STATUS_ENUM - statuses)

    expected_version = _canonical_protocol_version(EXPECTED_PROTOCOL_VERSION)
    actual_version = _canonical_protocol_version(version)
    if actual_version is None:
        errors.append(f"version_mismatch(expected={EXPECTED_PROTOCOL_VERSION}, got={version})")
    elif actual_version != expected_version:
        errors.append(
            f"version_mismatch(expected={EXPECTED_PROTOCOL_VERSION}, got={version})"
        )
    if missing_request:
        errors.append(f"missing_request_fields({', '.join(missing_request)})")
    if missing_response:
        errors.append(f"missing_response_fields({', '.join(missing_response)})")
    if missing_status:
        errors.append(f"missing_status_values({', '.join(missing_status)})")
    if EXPECTED_COMPAT_LINE not in text:
        warnings.append("compatibility_line_missing")

    return ProtocolCheck(
        path=path,
        exists=True,
        version=version,
        request_fields=request_fields,
        response_fields=response_fields,
        statuses=statuses,
        errors=errors,
        warnings=warnings,
    )


def _load_workspace_repos(path: Path) -> List[Path]:
    if not path.exists():
        return []

    out: List[Path] = []
    seen: Set[Path] = set()
    base = path.parent

    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        candidate = Path(line)
        if not candidate.is_absolute():
            win = _windows_to_wsl(line)
            if win is not None:
                candidate = win
            else:
                candidate = (base / line).resolve()
        if candidate.exists() and candidate.is_dir():
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                out.append(resolved)
    return out


def _protocol_candidates(root: Path, workspace_repos: List[Path]) -> List[Path]:
    candidates: List[Path] = []
    seen: Set[Path] = set()

    local_candidates = [
        root / "Workbench" / "protocols" / "AGENT_INTEROP_V1.md",
        root / "guild" / "protocols" / "AGENT_INTEROP_V1.md",
    ]

    for p in local_candidates:
        resolved = p.resolve()
        if resolved not in seen:
            seen.add(resolved)
            candidates.append(resolved)

    for repo in workspace_repos:
        p = repo / "protocols" / "AGENT_INTEROP_V1.md"
        resolved = p.resolve()
        if resolved not in seen:
            seen.add(resolved)
            candidates.append(resolved)

    return candidates


def _validate_schema_assets(root: Path) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    schema_path = root / "contracts" / "schema" / "agent-repo-interop-envelope.v1.schema.json"
    example_path = root / "contracts" / "examples" / "agent-repo-interop-envelope.v1.example.json"
    registry_path = root / "contracts" / "contracts.json"

    if not schema_path.exists():
        errors.append(f"missing_schema_file({schema_path})")
        return errors, warnings
    if not example_path.exists():
        errors.append(f"missing_example_file({example_path})")
        return errors, warnings
    if not registry_path.exists():
        errors.append(f"missing_registry_file({registry_path})")
        return errors, warnings

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    example = json.loads(example_path.read_text(encoding="utf-8"))
    registry = json.loads(registry_path.read_text(encoding="utf-8"))

    schema_required = set(schema.get("required") or [])
    missing_example_required = sorted(
        key for key in schema_required if key not in example
    )
    if missing_example_required:
        errors.append(
            "example_missing_required(" + ", ".join(missing_example_required) + ")"
        )

    schemas = registry.get("schemas") or []
    if not isinstance(schemas, list):
        errors.append("registry_invalid_schemas_shape")
    else:
        found = False
        for item in schemas:
            if not isinstance(item, dict):
                continue
            if item.get("name") == "AgentRepoInteropEnvelope":
                found = True
                break
        if not found:
            errors.append("registry_missing_AgentRepoInteropEnvelope")

    try:
        import jsonschema  # type: ignore

        jsonschema.validate(instance=example, schema=schema)
    except ModuleNotFoundError:
        warnings.append("jsonschema_not_installed(strict_schema_validation_skipped)")
    except Exception as exc:
        errors.append(f"jsonschema_validation_failed({exc})")

    return errors, warnings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate ARIP contract and protocol files.")
    parser.add_argument(
        "--root",
        default=str(REPO_ROOT),
        help="Repository root (default: auto-detected)",
    )
    parser.add_argument(
        "--workspace-repos-file",
        default=str(REPO_ROOT / "config" / "workspace" / "repos.txt"),
        help="Workspace repos registry (used to include neighboring repos)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on warnings in addition to errors",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root)
    if not root.is_absolute():
        root = (Path.cwd() / root).resolve()
    if not root.exists():
        print(f"[ERROR] root not found: {root}")
        return 1

    repos_file = Path(args.workspace_repos_file)
    if not repos_file.is_absolute():
        repos_file = (Path.cwd() / repos_file).resolve()

    errors: List[str] = []
    warnings: List[str] = []

    print(f"[INFO] Root: {root}")
    print(f"[INFO] Workspace repos file: {repos_file}")

    schema_errors, schema_warnings = _validate_schema_assets(root)
    errors.extend(schema_errors)
    warnings.extend(schema_warnings)

    workspace_repos = _load_workspace_repos(repos_file)
    protocol_files = _protocol_candidates(root, workspace_repos)

    if not protocol_files:
        warnings.append("no_protocol_files_discovered")

    protocol_errors = 0
    protocol_warnings = 0
    checked = 0

    print()
    print("Protocol checks:")
    for path in protocol_files:
        report = _parse_protocol_file(path)
        if not report.exists:
            continue
        checked += 1
        status = "OK"
        if report.errors:
            status = "ERROR"
            protocol_errors += len(report.errors)
        elif report.warnings:
            status = "WARN"
            protocol_warnings += len(report.warnings)
        print(f"- [{status}] {path}")
        for item in report.errors:
            print(f"    error: {item}")
        for item in report.warnings:
            print(f"    warn: {item}")

    print()
    print(f"[INFO] Protocol files checked: {checked}")
    if schema_errors:
        for item in schema_errors:
            print(f"[ERROR] {item}")
    if schema_warnings:
        for item in schema_warnings:
            print(f"[WARN] {item}")

    total_errors = len(errors) + protocol_errors
    total_warnings = len(warnings) + protocol_warnings
    if total_errors:
        print(f"[ERROR] Validation failed with {total_errors} error(s).")
        return 1
    if total_warnings and args.strict:
        print(f"[ERROR] Strict mode failed with {total_warnings} warning(s).")
        return 2
    print("[OK] Agent interop contract validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
