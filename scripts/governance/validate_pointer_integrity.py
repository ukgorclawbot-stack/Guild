#!/usr/bin/env python3
"""Validate consumer pointers to Library canonical source-of-truth artifacts."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

UPSTREAM_PREFIX = "Upstream source of truth:"

DEFAULT_POINTER_DOCS = (
    "docs/governance/FEDERATION_CONTRACT_V1_DRAFT.md",
    "docs/planning/HYBRID_FEDERATION_EXECUTION_PLAN_2026-02-25.md",
    "docs/governance/CONTROL_PLANE_DATA_PLANE_DB_OWNERSHIP_AAS_CONSUMER_CONTRACT.md",
)

DEFAULT_POINTER_JSON = (
    "config/governance/ownership_map.json",
    "config/runtime_profiles/stable-core-federated.json",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate pointer docs/json that reference Library source-of-truth artifacts."
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument(
        "--pointer-doc",
        action="append",
        dest="pointer_docs",
        default=None,
        help="Pointer markdown doc to validate (repeatable).",
    )
    parser.add_argument(
        "--pointer-json",
        action="append",
        dest="pointer_json",
        default=None,
        help="Pointer JSON file to validate (repeatable).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/pointer_integrity_status.json"),
        help="Validation report output path.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success while still writing warnings/errors.",
    )
    return parser.parse_args()


def _resolve(repo_root: Path, path: Path) -> Path:
    return path if path.is_absolute() else (repo_root / path)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_upstream_path(text: str) -> str | None:
    for line in text.splitlines():
        if not line.strip().startswith(UPSTREAM_PREFIX):
            continue
        match = re.search(r"`([^`]+)`", line)
        if match:
            return match.group(1).strip()
        raw = line.split(UPSTREAM_PREFIX, 1)[1].strip()
        return raw or None
    return None


def _read_text(path: Path) -> tuple[str | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return path.read_text(encoding="utf-8"), None
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="ignore"), None
    except Exception:
        return None, "read_error"


def evaluate(
    repo_root: Path,
    pointer_docs: list[str],
    pointer_json: list[str],
) -> dict[str, Any]:
    warnings: list[str] = []
    errors: list[str] = []

    doc_results: list[dict[str, Any]] = []
    for rel in pointer_docs:
        path = repo_root / rel
        result: dict[str, Any] = {
            "path": rel,
            "exists": path.exists(),
            "has_upstream": False,
            "upstream_path": None,
            "upstream_exists": False,
            "ok": False,
        }
        text, err = _read_text(path)
        if err:
            errors.append(f"{rel}:{err}")
            doc_results.append(result)
            continue

        assert text is not None
        upstream_path = _extract_upstream_path(text)
        if not upstream_path:
            errors.append(f"{rel}:missing_upstream_source_of_truth")
            doc_results.append(result)
            continue

        result["has_upstream"] = True
        result["upstream_path"] = upstream_path
        upstream_full = repo_root / upstream_path
        result["upstream_exists"] = upstream_full.exists()
        if not upstream_full.exists():
            errors.append(f"{rel}:upstream_path_missing:{upstream_path}")

        if "Pointer Contract" not in text:
            warnings.append(f"{rel}:pointer_contract_heading_missing")

        if not upstream_path.startswith("Library/docs/source-of-truth/"):
            warnings.append(
                f"{rel}:upstream_path_not_under_library_source_of_truth:{upstream_path}"
            )

        result["ok"] = result["upstream_exists"]
        doc_results.append(result)

    json_results: list[dict[str, Any]] = []
    for rel in pointer_json:
        path = repo_root / rel
        result: dict[str, Any] = {
            "path": rel,
            "exists": path.exists(),
            "has_source_of_truth": False,
            "source_of_truth": None,
            "source_exists": False,
            "ok": False,
        }

        if not path.exists():
            errors.append(f"{rel}:missing")
            json_results.append(result)
            continue

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{rel}:invalid_json:{type(exc).__name__}:{exc}")
            json_results.append(result)
            continue

        source = str(payload.get("source_of_truth") or "").strip()
        if not source:
            errors.append(f"{rel}:missing_source_of_truth")
            json_results.append(result)
            continue

        result["has_source_of_truth"] = True
        result["source_of_truth"] = source
        source_full = repo_root / source
        result["source_exists"] = source_full.exists()
        if not source_full.exists():
            errors.append(f"{rel}:source_of_truth_path_missing:{source}")

        if not source.startswith("Library/docs/source-of-truth/"):
            warnings.append(
                f"{rel}:source_of_truth_not_under_library_source_of_truth:{source}"
            )

        result["ok"] = result["source_exists"]
        json_results.append(result)

    return {
        "schemaName": "PointerIntegrityStatus",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "pointerDocs": doc_results,
        "pointerJson": json_results,
        "warnings": warnings,
        "errors": errors,
        "ok": len(errors) == 0,
    }


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    out_path = _resolve(repo_root, args.json_out)

    pointer_docs = args.pointer_docs or list(DEFAULT_POINTER_DOCS)
    pointer_json = args.pointer_json or list(DEFAULT_POINTER_JSON)

    payload = evaluate(
        repo_root=repo_root,
        pointer_docs=list(pointer_docs),
        pointer_json=list(pointer_json),
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("pointer-integrity-validate")
    print(f"pointer_docs: {len(pointer_docs)}")
    print(f"pointer_json: {len(pointer_json)}")
    print(f"warnings: {len(payload['warnings'])}")
    print(f"errors: {len(payload['errors'])}")
    print(f"status: {'ok' if payload['ok'] else 'failed'}")
    print(f"wrote: {out_path}")

    if payload["ok"] or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
