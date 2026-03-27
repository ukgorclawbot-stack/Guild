#!/usr/bin/env python3
"""Build deterministic AAS mirror from Library canonical control-plane artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CANONICAL_FILES = (
    "Library/catalog/component_versions.json",
    "Library/catalog/component_lifecycle_index.json",
    "Library/catalog/resource_catalog.json",
    "Library/catalog/blueprint_archive_index.json",
)

DEFAULT_JSON_OUT = Path("artifacts/diagnostics/library_control_plane_mirror.json")
DEFAULT_DB_PATH = Path(os.getenv("AAS_DB_PATH", "artifacts/aas.db"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build/update AAS runtime mirror from Library canonical artifacts."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Mirror artifact output path (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"AAS runtime DB path (default: {DEFAULT_DB_PATH}).",
    )
    parser.add_argument(
        "--db-write-mode",
        choices=("auto", "always", "never"),
        default="auto",
        help=(
            "DB mirror write mode. auto=write only if DB exists, "
            "always=create/write, never=skip DB writes."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute mirror status without writing outputs.",
    )
    parser.add_argument(
        "--require-library-sources",
        action="store_true",
        help="Fail when canonical Library files are missing.",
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


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stable_payload_hash(payload: dict[str, Any] | None) -> str | None:
    if not isinstance(payload, dict):
        return None
    normalized = dict(payload)
    normalized.pop("generatedUtc", None)
    encoded = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return _sha256_bytes(encoded)


def _parsed_kind(payload: Any) -> str:
    if isinstance(payload, dict):
        return "object"
    if isinstance(payload, list):
        return "array"
    if payload is None:
        return "null"
    return type(payload).__name__


def _item_count(payload: Any) -> int | None:
    if isinstance(payload, dict):
        return len(payload)
    if isinstance(payload, list):
        return len(payload)
    return None


def _db_should_write(path: Path, mode: str) -> tuple[bool, str]:
    if mode == "never":
        return False, "db_write_mode_never"
    if mode == "always":
        return True, "db_write_mode_always"
    if path.exists():
        return True, "db_exists_auto"
    return False, "db_missing_auto"


def _upsert_db_mirror(db_path: Path, entries: list[dict[str, Any]], dry_run: bool) -> dict[str, Any]:
    if dry_run:
        return {
            "attempted": False,
            "writtenRecords": 0,
            "table": "library_control_plane_mirror",
            "changed": False,
            "reason": "dry_run",
        }

    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS library_control_plane_mirror (
              canonical_path TEXT PRIMARY KEY,
              content_sha256 TEXT NOT NULL,
              content_json TEXT NOT NULL,
              mirrored_at_utc TEXT NOT NULL
            )
            """
        )
        written = 0
        for entry in entries:
            if not entry.get("exists"):
                continue
            canonical_path = str(entry["canonicalPath"])
            content_sha = str(entry["sha256"])
            content_json = json.dumps(entry.get("data"), sort_keys=True, separators=(",", ":"))
            conn.execute(
                """
                INSERT INTO library_control_plane_mirror (
                  canonical_path, content_sha256, content_json, mirrored_at_utc
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(canonical_path) DO UPDATE SET
                  content_sha256=excluded.content_sha256,
                  content_json=excluded.content_json,
                  mirrored_at_utc=excluded.mirrored_at_utc
                """,
                (canonical_path, content_sha, content_json, _now_utc()),
            )
            written += 1
        conn.commit()
        return {
            "attempted": True,
            "writtenRecords": written,
            "table": "library_control_plane_mirror",
            "changed": written > 0,
            "reason": "ok",
        }
    finally:
        conn.close()


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    out_path = _resolve(repo_root, args.json_out)
    db_path = _resolve(repo_root, args.db_path)

    warnings: list[str] = []
    errors: list[str] = []
    external_dependencies: list[dict[str, Any]] = []

    entries: list[dict[str, Any]] = []
    combined_hash_source: list[str] = []
    missing_sources: list[str] = []

    for rel in CANONICAL_FILES:
        source_path = repo_root / rel
        text, err = _read_text(source_path)
        if err:
            missing_sources.append(rel)
            external_dependencies.append(
                {
                    "type": "missing_library_canonical_artifact",
                    "path": rel,
                    "reason": "library_path_unavailable_or_not_checked_out",
                }
            )
            entries.append(
                {
                    "canonicalPath": rel,
                    "sourcePath": str(source_path),
                    "exists": False,
                    "error": err,
                    "sha256": None,
                    "sizeBytes": None,
                    "kind": None,
                    "itemCount": None,
                    "data": None,
                }
            )
            continue

        assert text is not None
        raw_bytes = text.encode("utf-8")
        file_sha = _sha256_bytes(raw_bytes)
        try:
            parsed = json.loads(text)
        except Exception:
            parsed = {"_raw": text}
            warnings.append(f"{rel}:invalid_json_fallback_raw_mirror")

        entry = {
            "canonicalPath": rel,
            "sourcePath": str(source_path),
            "exists": True,
            "error": None,
            "sha256": file_sha,
            "sizeBytes": len(raw_bytes),
            "kind": _parsed_kind(parsed),
            "itemCount": _item_count(parsed),
            "data": parsed,
        }
        entries.append(entry)
        combined_hash_source.append(f"{rel}:{file_sha}")

    if missing_sources:
        message = (
            "library canonical source path(s) unavailable: "
            + ", ".join(sorted(missing_sources))
        )
        if args.require_library_sources:
            errors.append(message)
        else:
            warnings.append(message)

    combined_hash = _sha256_bytes("\n".join(sorted(combined_hash_source)).encode("utf-8"))
    existing_text, existing_err = _read_text(out_path)
    previous_hash = None
    previous_payload: dict[str, Any] | None = None
    if existing_err is None and existing_text is not None:
        try:
            previous_payload = json.loads(existing_text)
        except Exception:
            previous_payload = None
        previous_hash = _stable_payload_hash(previous_payload)

    db_write_enabled, db_reason = _db_should_write(db_path, args.db_write_mode)
    db_summary: dict[str, Any] = {
        "mode": args.db_write_mode,
        "path": str(db_path),
        "enabled": db_write_enabled,
        "reason": db_reason,
        "attempted": False,
        "writtenRecords": 0,
        "table": "library_control_plane_mirror",
        "changed": False,
    }

    if db_write_enabled:
        db_result = _upsert_db_mirror(db_path=db_path, entries=entries, dry_run=args.dry_run)
        db_summary.update(db_result)

    payload: dict[str, Any] = {
        "schemaName": "LibraryControlPlaneMirror",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(repo_root),
        "source": {
            "canonicalFiles": list(CANONICAL_FILES),
            "availableCount": len([e for e in entries if e["exists"]]),
            "missingCount": len([e for e in entries if not e["exists"]]),
            "combinedSha256": combined_hash,
        },
        "mirror": {
            "entryCount": len(entries),
            "canonicalEntries": entries,
        },
        "dbMirror": db_summary,
        "dryRun": bool(args.dry_run),
        "externalDependencies": external_dependencies,
        "warnings": warnings,
        "errors": errors,
        "ok": len(errors) == 0,
    }

    payload_text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    new_hash = _stable_payload_hash(payload)
    changed = previous_hash != new_hash

    if not args.dry_run and (changed or existing_err is not None):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload_text, encoding="utf-8")

    print("library-control-plane-mirror-build")
    print(f"canonical_files: {len(CANONICAL_FILES)}")
    print(f"available: {payload['source']['availableCount']}")
    print(f"missing: {payload['source']['missingCount']}")
    print(f"changed: {str(changed).lower()}")
    print(f"db_enabled: {str(db_write_enabled).lower()}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if payload['ok'] else 'failed'}")
    if args.dry_run:
        print(f"would_write: {out_path}")
    else:
        print(f"wrote: {out_path}")

    if payload["ok"]:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
