#!/usr/bin/env python3
"""Build deterministic AAS dependency read models from Library canonical artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEPENDENCY_GRAPH_PATH = "Library/catalog/dependency_graph.json"
DEPENDENCY_USAGE_INDEX_PATH = "Library/catalog/dependency_usage_index.json"
EXPORT_MANIFEST_PATH = (
    "Library/docs/source-of-truth/CONTROL_PLANE_DB_EXPORT_MANIFEST.json"
)

DEFAULT_JSON_OUT = Path("artifacts/diagnostics/library_dependency_mirror.json")
DEFAULT_DB_PATH = Path(os.getenv("AAS_DB_PATH", "artifacts/aas.db"))

CRITICALITY_RANK = {
    "unknown": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build/update AAS dependency read-model mirror from Library canonical artifacts."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--graph-path",
        type=Path,
        default=Path(DEPENDENCY_GRAPH_PATH),
        help=f"Library dependency graph path (default: {DEPENDENCY_GRAPH_PATH}).",
    )
    parser.add_argument(
        "--usage-path",
        type=Path,
        default=Path(DEPENDENCY_USAGE_INDEX_PATH),
        help=f"Library dependency usage index path (default: {DEPENDENCY_USAGE_INDEX_PATH}).",
    )
    parser.add_argument(
        "--manifest-path",
        type=Path,
        default=Path(EXPORT_MANIFEST_PATH),
        help=f"Control-plane export manifest path (default: {EXPORT_MANIFEST_PATH}).",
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
        "--consumer-dependencies-out",
        type=Path,
        help=(
            "Optional deterministic JSON output path for consumer_dependencies "
            "read model."
        ),
    )
    parser.add_argument(
        "--dependency-consumers-out",
        type=Path,
        help=(
            "Optional deterministic JSON output path for dependency_consumers "
            "read model."
        ),
    )
    parser.add_argument(
        "--dependency-alternatives-out",
        type=Path,
        help=(
            "Optional deterministic JSON output path for dependency_alternatives "
            "read model."
        ),
    )
    parser.add_argument(
        "--require-library-sources",
        action="store_true",
        help="Fail when required Library canonical sources are missing.",
    )
    parser.add_argument(
        "--allow-missing-sources",
        action="store_true",
        help="Downgrade missing Library sources to warnings for scaffolding mode.",
    )
    return parser.parse_args()


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, path: Path | None) -> Path | None:
    if path is None:
        return None
    if path.is_absolute():
        return path
    return root / path


def _repo_relpath(path: Path, repo_root: Path) -> str:
    return path.relative_to(repo_root).as_posix()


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


def _sorted_unique(values: list[str]) -> list[str]:
    return sorted(
        {str(item) for item in values if isinstance(item, str) and item.strip()}
    )


def _require_non_empty_str(
    value: Any,
    *,
    field: str,
    errors: list[str],
) -> str | None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{field}:expected_non_empty_string")
        return None
    return value.strip()


def _require_list_of_str(
    value: Any,
    *,
    field: str,
    errors: list[str],
    allow_missing: bool = False,
) -> list[str]:
    if value is None and allow_missing:
        return []
    if not isinstance(value, list):
        errors.append(f"{field}:expected_list")
        return []
    normalized: list[str] = []
    for idx, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{field}[{idx}]:expected_non_empty_string")
            continue
        normalized.append(item.strip())
    return _sorted_unique(normalized)


def _criticality_value(value: str) -> tuple[int, str]:
    normalized = value.strip().lower()
    return (CRITICALITY_RANK.get(normalized, 0), normalized)


def _max_criticality(values: list[str]) -> str:
    if not values:
        return "unknown"
    sorted_values = sorted(
        (str(value).strip() for value in values if str(value).strip()),
        key=lambda item: (_criticality_value(item)[0], item),
    )
    if not sorted_values:
        return "unknown"
    return sorted_values[-1]


def _validate_dependency_graph(
    payload: Any,
) -> tuple[list[str], list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["dependency_graph:expected_top_level_object"], [], []

    nodes = payload.get("nodes")
    edges = payload.get("edges")

    if not isinstance(nodes, list):
        errors.append("dependency_graph.nodes:expected_list")
    if not isinstance(edges, list):
        errors.append("dependency_graph.edges:expected_list")

    node_ids: list[str] = []
    if isinstance(nodes, list):
        seen_nodes: set[str] = set()
        for idx, node in enumerate(nodes):
            prefix = f"dependency_graph.nodes[{idx}]"
            if not isinstance(node, dict):
                errors.append(f"{prefix}:expected_object")
                continue
            node_id = _require_non_empty_str(
                node.get("id"),
                field=f"{prefix}.id",
                errors=errors,
            )
            if node_id is None:
                continue
            if node_id in seen_nodes:
                errors.append(f"{prefix}.id:duplicate:{node_id}")
                continue
            seen_nodes.add(node_id)
            node_ids.append(node_id)

    normalized_edges: list[dict[str, Any]] = []
    if isinstance(edges, list):
        for idx, edge in enumerate(edges):
            prefix = f"dependency_graph.edges[{idx}]"
            if not isinstance(edge, dict):
                errors.append(f"{prefix}:expected_object")
                continue

            consumer_id = _require_non_empty_str(
                edge.get("consumer_id"),
                field=f"{prefix}.consumer_id",
                errors=errors,
            )
            dependency_id = _require_non_empty_str(
                edge.get("dependency_id"),
                field=f"{prefix}.dependency_id",
                errors=errors,
            )
            relationship = _require_non_empty_str(
                edge.get("relationship"),
                field=f"{prefix}.relationship",
                errors=errors,
            )
            criticality = _require_non_empty_str(
                edge.get("criticality"),
                field=f"{prefix}.criticality",
                errors=errors,
            )
            alternatives = _require_list_of_str(
                edge.get("alternative_dependency_ids"),
                field=f"{prefix}.alternative_dependency_ids",
                errors=errors,
                allow_missing=True,
            )
            evidence_refs = _require_list_of_str(
                edge.get("evidence_refs"),
                field=f"{prefix}.evidence_refs",
                errors=errors,
                allow_missing=True,
            )
            reason = edge.get("reason")
            if reason is None:
                reason_text = ""
            elif isinstance(reason, str):
                reason_text = reason.strip()
            else:
                errors.append(f"{prefix}.reason:expected_string")
                reason_text = ""

            if (
                consumer_id is None
                or dependency_id is None
                or relationship is None
                or criticality is None
            ):
                continue

            normalized_edges.append(
                {
                    "consumer_id": consumer_id,
                    "dependency_id": dependency_id,
                    "relationship": relationship,
                    "criticality": criticality,
                    "reason": reason_text,
                    "alternative_dependency_ids": alternatives,
                    "evidence_refs": evidence_refs,
                }
            )

    return errors, normalized_edges, node_ids


def _validate_dependency_usage_index(
    payload: Any,
) -> tuple[list[str], list[dict[str, Any]]]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["dependency_usage_index:expected_top_level_object"], []

    dependencies = payload.get("dependencies")
    if not isinstance(dependencies, list):
        return ["dependency_usage_index.dependencies:expected_list"], []

    normalized_rows: list[dict[str, Any]] = []
    seen_dependencies: set[str] = set()
    for idx, row in enumerate(dependencies):
        prefix = f"dependency_usage_index.dependencies[{idx}]"
        if not isinstance(row, dict):
            errors.append(f"{prefix}:expected_object")
            continue

        dependency_id = _require_non_empty_str(
            row.get("dependency_id"),
            field=f"{prefix}.dependency_id",
            errors=errors,
        )
        consumer_ids = _require_list_of_str(
            row.get("consumer_ids"),
            field=f"{prefix}.consumer_ids",
            errors=errors,
        )
        relationship_types = _require_list_of_str(
            row.get("relationship_types"),
            field=f"{prefix}.relationship_types",
            errors=errors,
            allow_missing=True,
        )
        alternatives = _require_list_of_str(
            row.get("alternative_dependency_ids"),
            field=f"{prefix}.alternative_dependency_ids",
            errors=errors,
            allow_missing=True,
        )
        max_criticality = _require_non_empty_str(
            row.get("max_criticality"),
            field=f"{prefix}.max_criticality",
            errors=errors,
        )

        raw_count = row.get("consumer_count")
        if not isinstance(raw_count, int) or raw_count < 0:
            errors.append(f"{prefix}.consumer_count:expected_non_negative_integer")
            consumer_count = len(consumer_ids)
        else:
            consumer_count = raw_count

        if dependency_id is None or max_criticality is None:
            continue

        if dependency_id in seen_dependencies:
            errors.append(f"{prefix}.dependency_id:duplicate:{dependency_id}")
            continue
        seen_dependencies.add(dependency_id)

        if consumer_count != len(consumer_ids):
            errors.append(
                f"{prefix}.consumer_count:mismatch_expected_{len(consumer_ids)}_got_{consumer_count}"
            )

        normalized_rows.append(
            {
                "dependency_id": dependency_id,
                "consumer_ids": consumer_ids,
                "consumer_count": consumer_count,
                "relationship_types": relationship_types,
                "max_criticality": max_criticality,
                "alternative_dependency_ids": alternatives,
            }
        )

    return errors, normalized_rows


def _validate_cross_consistency(
    edges: list[dict[str, Any]],
    usage_rows: list[dict[str, Any]],
) -> list[str]:
    errors: list[str] = []

    graph_by_dependency: dict[str, list[dict[str, Any]]] = {}
    for edge in edges:
        graph_by_dependency.setdefault(str(edge["dependency_id"]), []).append(edge)

    usage_by_dependency = {str(row["dependency_id"]): row for row in usage_rows}
    graph_dependencies = set(graph_by_dependency.keys())
    usage_dependencies = set(usage_by_dependency.keys())

    missing_from_usage = sorted(graph_dependencies - usage_dependencies)
    if missing_from_usage:
        errors.append(
            "dependency_usage_index:missing_dependencies_from_graph:"
            + ",".join(missing_from_usage)
        )

    missing_from_graph = sorted(usage_dependencies - graph_dependencies)
    if missing_from_graph:
        errors.append(
            "dependency_usage_index:contains_dependencies_not_in_graph:"
            + ",".join(missing_from_graph)
        )

    for dependency_id in sorted(graph_dependencies & usage_dependencies):
        edges_for_dependency = graph_by_dependency[dependency_id]
        usage_row = usage_by_dependency[dependency_id]

        graph_consumers = _sorted_unique(
            [str(edge["consumer_id"]) for edge in edges_for_dependency]
        )
        graph_relationships = _sorted_unique(
            [str(edge["relationship"]) for edge in edges_for_dependency]
        )
        graph_max_criticality = _max_criticality(
            [str(edge["criticality"]) for edge in edges_for_dependency]
        )

        if usage_row["consumer_ids"] != graph_consumers:
            errors.append(
                "dependency_usage_index.consumer_ids:mismatch:"
                f"{dependency_id}:expected={graph_consumers}:got={usage_row['consumer_ids']}"
            )
        if usage_row["consumer_count"] != len(graph_consumers):
            errors.append(
                "dependency_usage_index.consumer_count:mismatch:"
                f"{dependency_id}:expected={len(graph_consumers)}:"
                f"got={usage_row['consumer_count']}"
            )
        if usage_row["relationship_types"] != graph_relationships:
            errors.append(
                "dependency_usage_index.relationship_types:mismatch:"
                f"{dependency_id}:expected={graph_relationships}:"
                f"got={usage_row['relationship_types']}"
            )
        if (
            _criticality_value(usage_row["max_criticality"])[1]
            != _criticality_value(graph_max_criticality)[1]
        ):
            errors.append(
                "dependency_usage_index.max_criticality:mismatch:"
                f"{dependency_id}:expected={graph_max_criticality}:"
                f"got={usage_row['max_criticality']}"
            )

    return errors


def _normalize_manifest_path(path_value: str) -> str:
    normalized = path_value.strip().lstrip("./")
    if normalized.startswith("Library/"):
        return normalized
    return f"Library/{normalized}"


def _parse_manifest_hashes(payload: Any) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return {}, ["export_manifest:expected_top_level_object"]

    canonical_artifacts = payload.get("canonical_artifacts")
    if not isinstance(canonical_artifacts, list):
        return {}, ["export_manifest.canonical_artifacts:expected_list"]

    hashes: dict[str, str] = {}
    for idx, row in enumerate(canonical_artifacts):
        prefix = f"export_manifest.canonical_artifacts[{idx}]"
        if not isinstance(row, dict):
            errors.append(f"{prefix}:expected_object")
            continue
        path_value = row.get("path")
        sha256_value = row.get("sha256")
        if not isinstance(path_value, str) or not path_value.strip():
            errors.append(f"{prefix}.path:expected_non_empty_string")
            continue
        if not isinstance(sha256_value, str) or len(sha256_value.strip()) != 64:
            errors.append(f"{prefix}.sha256:expected_64_char_hex_string")
            continue

        normalized = _normalize_manifest_path(path_value)
        sha = sha256_value.strip().lower()
        if normalized in hashes and hashes[normalized] != sha:
            errors.append(f"{prefix}.path:conflicting_hash_for:{normalized}")
            continue
        hashes[normalized] = sha
    return hashes, errors


def _build_read_models(
    edges: list[dict[str, Any]],
    usage_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    consumer_dependencies: list[dict[str, Any]] = []
    for edge in sorted(
        edges,
        key=lambda item: (
            str(item["consumer_id"]),
            str(item["dependency_id"]),
            str(item["relationship"]),
            str(item["criticality"]),
        ),
    ):
        consumer_dependencies.append(
            {
                "consumerId": str(edge["consumer_id"]),
                "dependencyId": str(edge["dependency_id"]),
                "relationship": str(edge["relationship"]),
                "criticality": str(edge["criticality"]),
                "reason": str(edge.get("reason") or ""),
                "alternatives": _sorted_unique(
                    list(edge.get("alternative_dependency_ids") or [])
                ),
            }
        )

    dependency_consumers: list[dict[str, Any]] = []
    for row in sorted(usage_rows, key=lambda item: str(item["dependency_id"])):
        dependency_consumers.append(
            {
                "dependencyId": str(row["dependency_id"]),
                "consumers": _sorted_unique(list(row["consumer_ids"])),
                "consumerCount": int(row["consumer_count"]),
                "maxCriticality": str(row["max_criticality"]),
                "relationshipTypes": _sorted_unique(list(row["relationship_types"])),
                "alternatives": _sorted_unique(
                    list(row.get("alternative_dependency_ids") or [])
                ),
            }
        )

    alternatives_by_dependency: dict[str, set[str]] = {}
    for row in usage_rows:
        dependency_id = str(row["dependency_id"])
        alternatives_by_dependency.setdefault(dependency_id, set()).update(
            str(item)
            for item in list(row.get("alternative_dependency_ids") or [])
            if isinstance(item, str) and item.strip()
        )
    for edge in edges:
        dependency_id = str(edge["dependency_id"])
        alternatives_by_dependency.setdefault(dependency_id, set()).update(
            str(item)
            for item in list(edge.get("alternative_dependency_ids") or [])
            if isinstance(item, str) and item.strip()
        )

    dependency_alternatives = [
        {
            "dependencyId": dependency_id,
            "alternatives": sorted(alternatives),
            "alternativeCount": len(alternatives),
        }
        for dependency_id, alternatives in sorted(alternatives_by_dependency.items())
    ]

    return consumer_dependencies, dependency_consumers, dependency_alternatives


def _db_should_write(path: Path, mode: str) -> tuple[bool, str]:
    if mode == "never":
        return False, "db_write_mode_never"
    if mode == "always":
        return True, "db_write_mode_always"
    if path.exists():
        return True, "db_exists_auto"
    return False, "db_missing_auto"


def _upsert_db_read_models(
    db_path: Path,
    *,
    consumer_dependencies: list[dict[str, Any]],
    dependency_consumers: list[dict[str, Any]],
    dependency_alternatives: list[dict[str, Any]],
    dry_run: bool,
) -> dict[str, Any]:
    if dry_run:
        return {
            "attempted": False,
            "changed": False,
            "reason": "dry_run",
            "written": {
                "consumer_dependencies": 0,
                "dependency_consumers": 0,
                "dependency_alternatives": 0,
            },
        }

    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS consumer_dependencies (
              consumer_id TEXT NOT NULL,
              dependency_id TEXT NOT NULL,
              relationship TEXT NOT NULL,
              criticality TEXT NOT NULL,
              reason TEXT NOT NULL,
              alternatives_json TEXT NOT NULL,
              mirrored_at_utc TEXT NOT NULL,
              PRIMARY KEY (consumer_id, dependency_id, relationship)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dependency_consumers (
              dependency_id TEXT PRIMARY KEY,
              consumers_json TEXT NOT NULL,
              consumer_count INTEGER NOT NULL,
              max_criticality TEXT NOT NULL,
              relationship_types_json TEXT NOT NULL,
              alternatives_json TEXT NOT NULL,
              mirrored_at_utc TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dependency_alternatives (
              dependency_id TEXT PRIMARY KEY,
              alternatives_json TEXT NOT NULL,
              alternative_count INTEGER NOT NULL,
              mirrored_at_utc TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TEMP TABLE IF NOT EXISTS _tmp_consumer_dependency_keys (
              consumer_id TEXT NOT NULL,
              dependency_id TEXT NOT NULL,
              relationship TEXT NOT NULL,
              PRIMARY KEY (consumer_id, dependency_id, relationship)
            )
            """
        )
        conn.execute("DELETE FROM _tmp_consumer_dependency_keys")

        changes_before = conn.total_changes
        stamp = _now_utc()

        for row in consumer_dependencies:
            consumer_id = str(row["consumerId"])
            dependency_id = str(row["dependencyId"])
            relationship = str(row["relationship"])
            conn.execute(
                """
                INSERT INTO _tmp_consumer_dependency_keys (
                  consumer_id, dependency_id, relationship
                ) VALUES (?, ?, ?)
                ON CONFLICT(consumer_id, dependency_id, relationship) DO NOTHING
                """,
                (consumer_id, dependency_id, relationship),
            )
            conn.execute(
                """
                INSERT INTO consumer_dependencies (
                  consumer_id, dependency_id, relationship, criticality, reason,
                  alternatives_json, mirrored_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(consumer_id, dependency_id, relationship) DO UPDATE SET
                  criticality=excluded.criticality,
                  reason=excluded.reason,
                  alternatives_json=excluded.alternatives_json,
                  mirrored_at_utc=excluded.mirrored_at_utc
                """,
                (
                    consumer_id,
                    dependency_id,
                    relationship,
                    str(row["criticality"]),
                    str(row.get("reason") or ""),
                    json.dumps(row.get("alternatives") or [], separators=(",", ":")),
                    stamp,
                ),
            )

        conn.execute(
            """
            DELETE FROM consumer_dependencies
            WHERE NOT EXISTS (
              SELECT 1
              FROM _tmp_consumer_dependency_keys AS current_keys
              WHERE current_keys.consumer_id = consumer_dependencies.consumer_id
                AND current_keys.dependency_id = consumer_dependencies.dependency_id
                AND current_keys.relationship = consumer_dependencies.relationship
            )
            """
        )

        for row in dependency_consumers:
            conn.execute(
                """
                INSERT INTO dependency_consumers (
                  dependency_id, consumers_json, consumer_count, max_criticality,
                  relationship_types_json, alternatives_json, mirrored_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(dependency_id) DO UPDATE SET
                  consumers_json=excluded.consumers_json,
                  consumer_count=excluded.consumer_count,
                  max_criticality=excluded.max_criticality,
                  relationship_types_json=excluded.relationship_types_json,
                  alternatives_json=excluded.alternatives_json,
                  mirrored_at_utc=excluded.mirrored_at_utc
                """,
                (
                    str(row["dependencyId"]),
                    json.dumps(row.get("consumers") or [], separators=(",", ":")),
                    int(row["consumerCount"]),
                    str(row["maxCriticality"]),
                    json.dumps(
                        row.get("relationshipTypes") or [], separators=(",", ":")
                    ),
                    json.dumps(row.get("alternatives") or [], separators=(",", ":")),
                    stamp,
                ),
            )

        dependency_ids = [str(row["dependencyId"]) for row in dependency_consumers]
        if dependency_ids:
            placeholders = ",".join("?" for _ in dependency_ids)
            conn.execute(
                f"DELETE FROM dependency_consumers WHERE dependency_id NOT IN ({placeholders})",
                dependency_ids,
            )
        else:
            conn.execute("DELETE FROM dependency_consumers")

        for row in dependency_alternatives:
            conn.execute(
                """
                INSERT INTO dependency_alternatives (
                  dependency_id, alternatives_json, alternative_count, mirrored_at_utc
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(dependency_id) DO UPDATE SET
                  alternatives_json=excluded.alternatives_json,
                  alternative_count=excluded.alternative_count,
                  mirrored_at_utc=excluded.mirrored_at_utc
                """,
                (
                    str(row["dependencyId"]),
                    json.dumps(row.get("alternatives") or [], separators=(",", ":")),
                    int(row["alternativeCount"]),
                    stamp,
                ),
            )

        alternative_ids = [str(row["dependencyId"]) for row in dependency_alternatives]
        if alternative_ids:
            placeholders = ",".join("?" for _ in alternative_ids)
            conn.execute(
                f"DELETE FROM dependency_alternatives WHERE dependency_id NOT IN ({placeholders})",
                alternative_ids,
            )
        else:
            conn.execute("DELETE FROM dependency_alternatives")

        conn.commit()
        changes_after = conn.total_changes
        return {
            "attempted": True,
            "changed": (changes_after - changes_before) > 0,
            "reason": "ok",
            "written": {
                "consumer_dependencies": len(consumer_dependencies),
                "dependency_consumers": len(dependency_consumers),
                "dependency_alternatives": len(dependency_alternatives),
            },
        }
    finally:
        conn.close()


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()

    graph_path = _resolve(repo_root, args.graph_path)
    usage_path = _resolve(repo_root, args.usage_path)
    manifest_path = _resolve(repo_root, args.manifest_path)
    out_path = _resolve(repo_root, args.json_out)
    db_path = _resolve(repo_root, args.db_path)
    consumer_out_path = _resolve(repo_root, args.consumer_dependencies_out)
    dependency_consumers_out_path = _resolve(repo_root, args.dependency_consumers_out)
    dependency_alternatives_out_path = _resolve(
        repo_root, args.dependency_alternatives_out
    )

    warnings: list[str] = []
    errors: list[str] = []
    external_dependencies: list[dict[str, Any]] = []

    for output_path in (
        consumer_out_path,
        dependency_consumers_out_path,
        dependency_alternatives_out_path,
    ):
        if output_path is None:
            continue
        try:
            rel_output = output_path.relative_to(repo_root).as_posix()
        except ValueError:
            rel_output = output_path.as_posix()
        if rel_output.startswith("Library/"):
            errors.append(f"direct_write_to_library_forbidden:{rel_output}")

    source_hashes: dict[str, str] = {}
    source_details: dict[str, dict[str, Any]] = {}
    missing_sources_are_errors = (
        args.require_library_sources or not args.allow_missing_sources
    )

    def read_source(label: str, path: Path) -> Any | None:
        text, err = _read_text(path)
        if err:
            external_dependencies.append(
                {
                    "type": "missing_library_canonical_artifact",
                    "path": _repo_relpath(path, repo_root),
                    "reason": "library_path_unavailable_or_not_checked_out",
                }
            )
            if err == "missing":
                base_message = f"{label}:missing"
                if not missing_sources_are_errors:
                    warnings.append(base_message)
                else:
                    errors.append(base_message)
            message = f"{label}:source_unavailable:{err}:{path}"
            if not missing_sources_are_errors:
                warnings.append(message)
            else:
                errors.append(message)
            source_details[label] = {
                "path": str(path),
                "exists": False,
                "error": err,
                "sha256": None,
                "sizeBytes": None,
            }
            return None

        assert text is not None
        raw = path.read_bytes()
        sha256_value = _sha256_bytes(raw)
        source_hashes[_repo_relpath(path, repo_root)] = sha256_value
        source_details[label] = {
            "path": str(path),
            "exists": True,
            "error": None,
            "sha256": sha256_value,
            "sizeBytes": len(raw),
        }
        try:
            return json.loads(text)
        except Exception:
            errors.append(f"{label}:invalid_json:{path}")
            return None

    graph_payload = read_source("dependency_graph", graph_path)
    usage_payload = read_source("dependency_usage_index", usage_path)

    manifest_payload: Any | None = None
    manifest_hashes: dict[str, str] = {}
    manifest_errors: list[str] = []

    manifest_text, manifest_err = _read_text(manifest_path)
    manifest_available = manifest_err is None
    if manifest_err:
        warnings.append(
            f"export_manifest:source_unavailable:{manifest_err}:{manifest_path}"
        )
        external_dependencies.append(
            {
                "type": "missing_library_manifest",
                "path": _repo_relpath(manifest_path, repo_root),
                "reason": "manifest_unavailable_checksum_gate_skipped",
            }
        )
    else:
        assert manifest_text is not None
        try:
            manifest_payload = json.loads(manifest_text)
        except Exception:
            manifest_errors.append(f"export_manifest:invalid_json:{manifest_path}")
        if manifest_payload is not None:
            manifest_hashes, manifest_parse_errors = _parse_manifest_hashes(
                manifest_payload
            )
            manifest_errors.extend(manifest_parse_errors)

    if manifest_errors:
        errors.extend(manifest_errors)

    graph_errors: list[str] = []
    usage_errors: list[str] = []
    normalized_edges: list[dict[str, Any]] = []
    normalized_usage_rows: list[dict[str, Any]] = []

    if graph_payload is not None:
        graph_errors, normalized_edges, _ = _validate_dependency_graph(graph_payload)
        errors.extend(graph_errors)
    if usage_payload is not None:
        usage_errors, normalized_usage_rows = _validate_dependency_usage_index(
            usage_payload
        )
        errors.extend(usage_errors)

    if (
        graph_payload is not None
        and usage_payload is not None
        and not graph_errors
        and not usage_errors
    ):
        errors.extend(
            _validate_cross_consistency(
                edges=normalized_edges,
                usage_rows=normalized_usage_rows,
            )
        )

    manifest_entry_missing: list[str] = []
    manifest_hash_mismatches: list[str] = []
    if manifest_available and manifest_hashes:
        for rel in (
            _repo_relpath(graph_path, repo_root),
            _repo_relpath(usage_path, repo_root),
        ):
            expected = manifest_hashes.get(rel)
            actual = source_hashes.get(rel)
            if expected is None:
                manifest_entry_missing.append(rel)
                continue
            if actual is None:
                continue
            if expected != actual:
                manifest_hash_mismatches.append(
                    f"{rel}:expected={expected}:actual={actual}"
                )
                catalog_rel = rel.replace("Library/", "", 1)
                errors.append(f"manifest.sha256_mismatch:{catalog_rel}")
        if manifest_entry_missing:
            errors.append(
                "export_manifest:missing_hash_entries_for:"
                + ",".join(sorted(manifest_entry_missing))
            )
        if manifest_hash_mismatches:
            errors.extend(
                [f"checksum_drift:{item}" for item in sorted(manifest_hash_mismatches)]
            )

    (
        consumer_dependencies,
        dependency_consumers,
        dependency_alternatives,
    ) = _build_read_models(
        edges=normalized_edges,
        usage_rows=normalized_usage_rows,
    )

    db_write_enabled, db_reason = _db_should_write(db_path, args.db_write_mode)
    db_summary: dict[str, Any] = {
        "mode": args.db_write_mode,
        "path": str(db_path),
        "enabled": db_write_enabled,
        "reason": db_reason,
        "attempted": False,
        "changed": False,
        "written": {
            "consumer_dependencies": 0,
            "dependency_consumers": 0,
            "dependency_alternatives": 0,
        },
    }
    if db_write_enabled:
        db_summary.update(
            _upsert_db_read_models(
                db_path=db_path,
                consumer_dependencies=consumer_dependencies,
                dependency_consumers=dependency_consumers,
                dependency_alternatives=dependency_alternatives,
                dry_run=args.dry_run,
            )
        )

    combined_sha = _sha256_bytes(
        "\n".join(
            sorted(f"{path}:{sha}" for path, sha in source_hashes.items() if path)
        ).encode("utf-8")
    )

    existing_text, existing_err = _read_text(out_path)
    previous_payload: dict[str, Any] | None = None
    previous_hash: str | None = None
    if existing_err is None and existing_text is not None:
        try:
            previous_payload = json.loads(existing_text)
        except Exception:
            previous_payload = None
        previous_hash = _stable_payload_hash(previous_payload)

    payload: dict[str, Any] = {
        "schemaName": "LibraryDependencyMirror",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(repo_root),
        "source": {
            "graphPath": str(graph_path),
            "usagePath": str(usage_path),
            "manifestPath": str(manifest_path),
            "combinedSha256": combined_sha,
            "availableCount": len(
                [detail for detail in source_details.values() if detail.get("exists")]
            ),
            "missingCount": len(
                [
                    detail
                    for detail in source_details.values()
                    if not detail.get("exists")
                ]
            ),
            "details": source_details,
            "checksumGate": {
                "manifestAvailable": manifest_available,
                "checked": bool(manifest_available and manifest_hashes),
                "missingManifestEntries": manifest_entry_missing,
                "mismatches": manifest_hash_mismatches,
                "ok": len(manifest_entry_missing) == 0
                and len(manifest_hash_mismatches) == 0
                and not manifest_errors,
            },
        },
        "readModels": {
            "consumer_dependencies": consumer_dependencies,
            "dependency_consumers": dependency_consumers,
            "dependency_alternatives": dependency_alternatives,
        },
        "dbMirror": db_summary,
        "dryRun": bool(args.dry_run),
        "externalDependencies": external_dependencies,
        "warnings": sorted(set(warnings)),
        "errors": sorted(set(errors)),
    }
    payload["ok"] = len(payload["errors"]) == 0

    payload_text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    new_hash = _stable_payload_hash(payload)
    changed = previous_hash != new_hash

    if not args.dry_run and (changed or existing_err is not None):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload_text, encoding="utf-8")

    if not args.dry_run:
        per_model_outputs = (
            (consumer_out_path, "consumer_dependencies", consumer_dependencies),
            (
                dependency_consumers_out_path,
                "dependency_consumers",
                dependency_consumers,
            ),
            (
                dependency_alternatives_out_path,
                "dependency_alternatives",
                dependency_alternatives,
            ),
        )
        for path, _, rows in per_model_outputs:
            if path is None:
                continue
            if path.exists():
                existing_rows_text, _ = _read_text(path)
            else:
                existing_rows_text = None
            rows_text = json.dumps(rows, indent=2, sort_keys=True) + "\n"
            if existing_rows_text != rows_text:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(rows_text, encoding="utf-8")

    print("library-dependency-mirror-build")
    print(f"consumer_dependencies: {len(consumer_dependencies)}")
    print(f"dependency_consumers: {len(dependency_consumers)}")
    print(f"dependency_alternatives: {len(dependency_alternatives)}")
    print(f"changed: {str(changed).lower()}")
    print(f"mirror_changed: {str(changed).lower()}")
    print(f"db_enabled: {str(db_write_enabled).lower()}")
    print(f"warnings: {len(payload['warnings'])}")
    print(f"errors: {len(payload['errors'])}")
    for warning in payload["warnings"]:
        print(f"warning: {warning}")
    for error in payload["errors"]:
        print(f"error: {error}")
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
