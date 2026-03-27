#!/usr/bin/env python3
"""Validate AAS read-only Library consumption contract enforcement."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROTECTED_CANONICAL_FILES = (
    "Library/catalog/component_versions.json",
    "Library/catalog/component_lifecycle_index.json",
    "Library/catalog/resource_catalog.json",
    "Library/catalog/blueprint_archive_index.json",
    "Library/catalog/dependency_graph.json",
    "Library/catalog/dependency_usage_index.json",
    "Library/docs/source-of-truth/DEPENDENCY_TRACKING_CONTRACT.md",
    "Library/docs/source-of-truth/CONTROL_PLANE_DB_EXPORT_MANIFEST.json",
)

PROTECTED_LIBRARY_WRITE_PREFIXES = ("Library/",)

REQUIRED_CONTRACT_PHRASES = (
    "Library owns control-plane canonical artifacts.",
    "AAS Hub owns runtime data-plane databases.",
    "AAS may build derived read models/mirrors from Library canonical artifacts.",
    "AAS must not directly mutate Library canonical artifact files.",
    "proposal/evidence handoff",
)

SCAN_DIRECTORIES = ("scripts", "core", "plugins", ".github/workflows")
SCAN_EXTENSIONS = {
    ".py",
    ".sh",
    ".ps1",
    ".yml",
    ".yaml",
    ".json",
    ".toml",
}

ALLOWED_WRITE_REFERENCE_FILES = {
    "scripts/validate_library_consumption_contract.py",
    "scripts/build_library_control_plane_mirror.py",
    "scripts/build_library_dependency_mirror.py",
}

LINE_WRITE_HINTS = (
    " write_text(",
    ".write_text(",
    " write_bytes(",
    ".write_bytes(",
    " json.dump(",
    "yaml.dump(",
    "yaml.safe_dump(",
    " shutil.copy(",
    " shutil.copy2(",
    " shutil.move(",
    " sed -i",
    " perl -i",
    " tee ",
    " cp ",
    " mv ",
    " > ",
    " >> ",
    " >library/",
    " >>library/",
    "--json-out ",
    "--markdown-out ",
    "--output ",
    "--out ",
    ".open(\"w\"",
    ".open('w'",
    ".open(\"a\"",
    ".open('a'",
    "open(\"",
    "open('",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Validate AAS compliance with Library canonical artifact read-only contract."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--contract-doc",
        type=Path,
        default=Path(
            "docs/governance/CONTROL_PLANE_DATA_PLANE_DB_OWNERSHIP_AAS_CONSUMER_CONTRACT.md"
        ),
        help="AAS consumer contract document path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/library_consumption_contract_status.json"),
        help="Validation status JSON path.",
    )
    parser.add_argument(
        "--require-library-sources",
        action="store_true",
        help="Fail when protected Library canonical files are missing.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success; still writes warnings/errors to report.",
    )
    return parser.parse_args()


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _read_text(path: Path) -> tuple[str | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return path.read_text(encoding="utf-8"), None
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="ignore"), None
    except Exception:
        return None, "read_error"


def _iter_scan_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for rel in SCAN_DIRECTORIES:
        base = root / rel
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() in SCAN_EXTENSIONS:
                files.append(path)
    return sorted(set(files))


def _line_indicates_write(line: str) -> bool:
    lower = f" {line.lower()} "
    if "open(" in lower and ", \"r\"" in lower:
        return False
    if "open(" in lower and ", 'r'" in lower:
        return False
    return any(token in lower for token in LINE_WRITE_HINTS)


def _scan_for_direct_writes(repo_root: Path) -> list[str]:
    violations: list[str] = []
    for path in _iter_scan_files(repo_root):
        rel = path.relative_to(repo_root).as_posix()
        if rel in ALLOWED_WRITE_REFERENCE_FILES:
            continue
        text, err = _read_text(path)
        if err:
            violations.append(f"{rel}:unreadable:{err}")
            continue
        assert text is not None

        text_lower = text.lower()
        referenced_protected = [
            item for item in PROTECTED_CANONICAL_FILES if item.lower() in text_lower
        ]

        write_like_lines: list[int] = []
        for idx, line in enumerate(text.splitlines(), start=1):
            line_lower = line.lower()
            mentions_library_prefix = any(
                prefix.lower() in line_lower for prefix in PROTECTED_LIBRARY_WRITE_PREFIXES
            )
            mentions_protected = any(item.lower() in line_lower for item in referenced_protected)
            writes_via_output_flags = mentions_library_prefix and any(
                flag in line_lower
                for flag in ("--json-out ", "--markdown-out ", "--output ", "--out ")
            )

            if not (_line_indicates_write(line) or writes_via_output_flags):
                continue
            if mentions_library_prefix or mentions_protected:
                write_like_lines.append(idx)

        if write_like_lines:
            lines = ",".join(str(i) for i in write_like_lines[:8])
            violations.append(
                f"{rel}:{lines}:direct_write_attempt_to_protected_library_canonical_file"
            )
            continue

        if not referenced_protected:
            continue

        has_generic_write_usage = any(
            token.strip() in text.lower()
            for token in (
                "write_text(",
                "write_bytes(",
                "json.dump(",
                "yaml.dump(",
                "yaml.safe_dump(",
                "shutil.copy(",
                "shutil.copy2(",
                "shutil.move(",
                "sed -i",
                " perl -i",
                " tee ",
                " cp ",
                " mv ",
            )
        )
        if has_generic_write_usage:
            violations.append(
                f"{rel}:references_protected_library_paths_with_write_like_apis; "
                "route changes via proposal/evidence handoff"
            )
    return violations


def _check_contract_doc(text: str, rel: str) -> list[str]:
    errors: list[str] = []
    for phrase in REQUIRED_CONTRACT_PHRASES:
        if phrase not in text:
            errors.append(f"{rel}:missing_required_phrase:{phrase!r}")
    return errors


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    contract_path = _resolve(repo_root, args.contract_doc)
    out_path = _resolve(repo_root, args.json_out)

    warnings: list[str] = []
    errors: list[str] = []
    external_dependencies: list[dict[str, Any]] = []

    contract_text, contract_err = _read_text(contract_path)
    if contract_err:
        errors.append(f"contract_doc:{contract_err}")
    else:
        assert contract_text is not None
        contract_rel = contract_path.relative_to(repo_root).as_posix()
        errors.extend(_check_contract_doc(contract_text, contract_rel))

    missing_sources: list[str] = []
    for rel in PROTECTED_CANONICAL_FILES:
        source_path = repo_root / rel
        if source_path.exists():
            continue
        missing_sources.append(rel)
        external_dependencies.append(
            {
                "type": "missing_library_canonical_artifact",
                "path": rel,
                "reason": "library_path_unavailable_or_not_checked_out",
            }
        )

    if missing_sources:
        message = (
            "library canonical source path(s) unavailable: "
            + ", ".join(sorted(missing_sources))
        )
        if args.require_library_sources:
            errors.append(message)
        else:
            warnings.append(message)

    violations = _scan_for_direct_writes(repo_root)
    errors.extend(violations)

    ok = len(errors) == 0
    payload = {
        "schemaName": "LibraryConsumptionContractStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(repo_root),
        "contractDoc": str(contract_path),
        "protectedCanonicalFiles": list(PROTECTED_CANONICAL_FILES),
        "checks": {
            "contract_phrases": contract_err is None,
            "source_presence_strict": bool(args.require_library_sources),
            "direct_write_scan": len(violations) == 0,
        },
        "externalDependencies": external_dependencies,
        "warnings": warnings,
        "errors": errors,
        "ok": ok,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("library-consumption-contract-validate")
    print(f"contract_doc: {contract_path}")
    print(f"protected_files: {len(PROTECTED_CANONICAL_FILES)}")
    print(f"external_dependencies: {len(external_dependencies)}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out_path}")

    if ok or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
