#!/usr/bin/env python3
"""Validate monitored dependency imports stay inside approved adapter boundaries."""

from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_POLICY = Path("config/governance/dependency_boundary_policy.json")
DEFAULT_BASELINE = Path("config/governance/dependency_boundary_baseline.json")
DEFAULT_JSON_OUT = Path("artifacts/diagnostics/dependency_boundary_status.json")

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    ".venv_ci",
    ".venv_wsl",
    ".venv_win",
    "venv",
    "env",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    "temp",
    "artifacts",
    "backups",
    "worktrees",
    ".mypy_cache",
    ".pytest_cache",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Validate monitored third-party imports are restricted to approved "
            "adapter boundary paths."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--policy",
        type=Path,
        default=DEFAULT_POLICY,
        help=f"Dependency boundary policy JSON path (default: {DEFAULT_POLICY}).",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        default=DEFAULT_BASELINE,
        help=(
            "Baseline violations JSON path used for ratchet enforcement "
            f"(default: {DEFAULT_BASELINE})."
        ),
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Status JSON output path (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--write-baseline",
        action="store_true",
        help="Write/refresh baseline using current findings.",
    )
    parser.add_argument(
        "--no-enforce-baseline",
        action="store_true",
        help="Do not fail on new baseline violations.",
    )
    parser.add_argument(
        "--fail-on-any-violation",
        action="store_true",
        help="Fail when any current violation exists (independent of baseline).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute status without writing outputs.",
    )
    return parser.parse_args()


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _repo_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_excluded_dir(name: str) -> bool:
    if name in EXCLUDED_DIRS:
        return True
    return name.startswith(".venv")


def _is_excluded_path(path: Path) -> bool:
    return any(_is_excluded_dir(part) for part in path.parts)


def _forbid_library_output(path: Path, root: Path, label: str) -> list[str]:
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        return []
    if rel == "Library" or rel.startswith("Library/"):
        return [f"direct_write_to_library_forbidden:{label}:{rel}"]
    return []


def _list_python_files(root: Path) -> list[Path]:
    try:
        proc = subprocess.run(
            ["rg", "--files", "--hidden", "-g", "*.py"],
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        proc = None

    if proc is not None and proc.returncode == 0:
        files: list[Path] = []
        for rel in sorted(
            line.strip() for line in proc.stdout.splitlines() if line.strip()
        ):
            candidate = root / rel
            if not candidate.is_file():
                continue
            if _is_excluded_path(candidate):
                continue
            files.append(candidate)
        return files

    files: list[Path] = []
    for current_root, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in sorted(dirnames) if not _is_excluded_dir(name)]
        base = Path(current_root)
        for filename in sorted(filenames):
            if not filename.endswith(".py"):
                continue
            candidate = base / filename
            if _is_excluded_path(candidate):
                continue
            files.append(candidate)
    return sorted(files)


def _load_policy(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("policy:expected_top_level_object")
    monitored = payload.get("monitored_imports")
    if not isinstance(monitored, dict) or not monitored:
        raise ValueError("policy.monitored_imports:expected_non_empty_object")
    return payload


def _normalize_str_list(payload: Any) -> list[str]:
    if not isinstance(payload, list):
        return []
    return sorted(
        {
            str(item).strip()
            for item in payload
            if isinstance(item, str) and str(item).strip()
        }
    )


def _extract_import_hits(path: Path) -> list[tuple[int, str]]:
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    hits: list[tuple[int, str]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", maxsplit=1)[0]
                hits.append((int(getattr(node, "lineno", 1)), root))
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root = node.module.split(".", maxsplit=1)[0]
                hits.append((int(getattr(node, "lineno", 1)), root))
    return hits


def _is_allowed_path(
    rel_path: str,
    *,
    allowed_prefixes: list[str],
    allowed_globs: list[str],
    ignored_paths: list[str],
    excluded_prefixes: list[str],
    excluded_globs: list[str],
) -> bool:
    for prefix in excluded_prefixes:
        if rel_path.startswith(prefix):
            return True
    for pattern in excluded_globs:
        if fnmatch.fnmatch(rel_path, pattern):
            return True
    if rel_path in ignored_paths:
        return True
    for pattern in ignored_paths:
        if fnmatch.fnmatch(rel_path, pattern):
            return True
    for prefix in allowed_prefixes:
        if rel_path.startswith(prefix):
            return True
    for pattern in allowed_globs:
        if fnmatch.fnmatch(rel_path, pattern):
            return True
    return False


def _violation_key(entry: dict[str, Any]) -> str:
    return f"{entry.get('path', '')}|{entry.get('dependency_id', '')}"


def _load_baseline(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not path.exists():
        return [], []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return [], ["baseline:expected_top_level_object"]
    violations = payload.get("violations")
    if not isinstance(violations, list):
        return [], ["baseline.violations:expected_list"]

    rows: list[dict[str, str]] = []
    warnings: list[str] = []
    for idx, item in enumerate(violations):
        if not isinstance(item, dict):
            warnings.append(f"baseline.violations[{idx}]:expected_object")
            continue
        path_value = item.get("path")
        dependency_id = item.get("dependency_id")
        if not isinstance(path_value, str) or not path_value.strip():
            warnings.append(
                f"baseline.violations[{idx}].path:expected_non_empty_string"
            )
            continue
        if not isinstance(dependency_id, str) or not dependency_id.strip():
            warnings.append(
                f"baseline.violations[{idx}].dependency_id:expected_non_empty_string"
            )
            continue
        rows.append(
            {
                "path": path_value.strip(),
                "dependency_id": dependency_id.strip(),
            }
        )
    rows = sorted(rows, key=lambda item: (item["path"], item["dependency_id"]))
    return rows, warnings


def _build_baseline_rows(violations: list[dict[str, Any]]) -> list[dict[str, str]]:
    unique = {
        (str(item["path"]), str(item["dependency_id"]))
        for item in violations
        if isinstance(item.get("path"), str)
        and isinstance(item.get("dependency_id"), str)
    }
    return [
        {"path": path_value, "dependency_id": dep_id}
        for path_value, dep_id in sorted(unique)
    ]


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    policy_path = _resolve(repo_root, args.policy)
    baseline_path = _resolve(repo_root, args.baseline)
    json_out = _resolve(repo_root, args.json_out)

    violations_out: list[str] = []
    violations_out.extend(_forbid_library_output(json_out, repo_root, "json_out"))
    if args.write_baseline:
        violations_out.extend(
            _forbid_library_output(baseline_path, repo_root, "baseline_out")
        )
    if violations_out:
        print("dependency-boundary-validate")
        print("status: error")
        for item in violations_out:
            print(f"- {item}")
        return 2

    policy = _load_policy(policy_path)
    monitored_imports = {
        str(name).strip(): str(dep).strip()
        for name, dep in dict(policy.get("monitored_imports", {})).items()
        if isinstance(name, str)
        and str(name).strip()
        and isinstance(dep, str)
        and str(dep).strip()
    }
    allowed_prefixes = _normalize_str_list(policy.get("allowed_path_prefixes"))
    allowed_globs = _normalize_str_list(policy.get("allowed_path_globs"))
    ignored_paths = _normalize_str_list(policy.get("ignored_paths"))
    excluded_prefixes = _normalize_str_list(policy.get("excluded_path_prefixes"))
    excluded_globs = _normalize_str_list(policy.get("excluded_path_globs"))

    files = _list_python_files(repo_root)
    violations: list[dict[str, Any]] = []
    parse_errors: list[str] = []
    scanned_files = 0
    monitored_hit_count = 0

    for path in files:
        rel = _repo_rel(path, repo_root)
        if _is_allowed_path(
            rel,
            allowed_prefixes=[],
            allowed_globs=[],
            ignored_paths=ignored_paths,
            excluded_prefixes=excluded_prefixes,
            excluded_globs=excluded_globs,
        ):
            continue
        try:
            hits = _extract_import_hits(path)
        except (OSError, UnicodeDecodeError, SyntaxError) as exc:
            parse_errors.append(f"{rel}:{type(exc).__name__}")
            continue

        scanned_files += 1
        for line, import_root in hits:
            dependency_id = monitored_imports.get(import_root)
            if dependency_id is None:
                continue
            monitored_hit_count += 1
            allowed = _is_allowed_path(
                rel,
                allowed_prefixes=allowed_prefixes,
                allowed_globs=allowed_globs,
                ignored_paths=ignored_paths,
                excluded_prefixes=excluded_prefixes,
                excluded_globs=excluded_globs,
            )
            if allowed:
                continue
            violations.append(
                {
                    "path": rel,
                    "line": line,
                    "import_root": import_root,
                    "dependency_id": dependency_id,
                }
            )

    violations = sorted(
        violations,
        key=lambda item: (
            str(item.get("path", "")),
            int(item.get("line", 0)),
            str(item.get("import_root", "")),
        ),
    )

    by_dependency: dict[str, int] = {}
    for item in violations:
        dep = str(item["dependency_id"])
        by_dependency[dep] = by_dependency.get(dep, 0) + 1

    baseline_rows, baseline_warnings = _load_baseline(baseline_path)
    current_keys = {_violation_key(item) for item in _build_baseline_rows(violations)}
    baseline_keys = {_violation_key(item) for item in baseline_rows}
    new_keys = sorted(current_keys - baseline_keys)
    resolved_keys = sorted(baseline_keys - current_keys)

    new_violations = [
        {
            "path": key.split("|", maxsplit=1)[0],
            "dependency_id": key.split("|", maxsplit=1)[1],
        }
        for key in new_keys
    ]
    resolved_violations = [
        {
            "path": key.split("|", maxsplit=1)[0],
            "dependency_id": key.split("|", maxsplit=1)[1],
        }
        for key in resolved_keys
    ]

    enforce_baseline = not args.no_enforce_baseline
    baseline_present = baseline_path.exists()
    should_fail = False
    fail_reasons: list[str] = []
    if args.fail_on_any_violation and violations:
        should_fail = True
        fail_reasons.append("violations_present")
    if enforce_baseline and baseline_present and new_violations:
        should_fail = True
        fail_reasons.append("baseline_new_violations")

    payload = {
        "schema_version": "1.0",
        "generated_utc": _now_utc(),
        "repo_root": str(repo_root),
        "policy_path": _repo_rel(policy_path, repo_root),
        "baseline_path": _repo_rel(baseline_path, repo_root),
        "files_scanned": scanned_files,
        "monitored_import_roots": sorted(monitored_imports.keys()),
        "allowed_path_prefixes": allowed_prefixes,
        "allowed_path_globs": allowed_globs,
        "excluded_path_prefixes": excluded_prefixes,
        "excluded_path_globs": excluded_globs,
        "monitored_hit_count": monitored_hit_count,
        "violation_count": len(violations),
        "violations_by_dependency": dict(sorted(by_dependency.items())),
        "violations": violations,
        "baseline": {
            "present": baseline_present
            or bool(args.write_baseline and not args.dry_run),
            "baseline_entry_count": len(baseline_rows),
            "new_violation_count": len(new_violations),
            "resolved_violation_count": len(resolved_violations),
            "new_violations": new_violations,
            "resolved_violations": resolved_violations,
            "warnings": baseline_warnings,
        },
        "parse_errors": parse_errors,
        "settings": {
            "enforce_baseline": enforce_baseline,
            "fail_on_any_violation": bool(args.fail_on_any_violation),
        },
        "ok": not should_fail,
        "status": "fail" if should_fail else "ok",
        "fail_reasons": fail_reasons,
    }

    if args.write_baseline and not args.dry_run:
        baseline_payload = {
            "schema_version": "1.0",
            "generated_utc": _now_utc(),
            "policy_path": _repo_rel(policy_path, repo_root),
            "violations": _build_baseline_rows(violations),
        }
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(
            json.dumps(baseline_payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    if not args.dry_run:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    print("dependency-boundary-validate")
    print(f"policy: {policy_path}")
    print(f"files_scanned: {scanned_files}")
    print(f"monitored_hit_count: {monitored_hit_count}")
    print(f"violation_count: {len(violations)}")
    print(f"baseline_present: {'true' if baseline_present else 'false'}")
    print(f"baseline_new_violations: {len(new_violations)}")
    print(f"baseline_resolved_violations: {len(resolved_violations)}")
    print(f"json_report: {json_out}")
    if args.write_baseline:
        print(f"baseline_written: {baseline_path}")
    if fail_reasons:
        print(f"status: fail ({','.join(fail_reasons)})")
        return 2
    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
