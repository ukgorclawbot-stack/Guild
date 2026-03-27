#!/usr/bin/env python3
"""Validate capability naming against governance standard."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

CANONICAL_CAP_RE = re.compile(r"^[a-z0-9]+(\.[a-z0-9_]+)+$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate capability naming")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repo root",
    )
    parser.add_argument(
        "--aliases",
        type=Path,
        default=Path("config/governance/capability_aliases.json"),
        help="Alias map JSON",
    )
    parser.add_argument(
        "--max-unmapped",
        type=int,
        default=-1,
        help="Fail if unmapped non-canonical capabilities exceed this value (-1 disables)",
    )
    parser.add_argument(
        "--fail-on-duplicates",
        action="store_true",
        help="Fail when a capability is owned by multiple components",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Optional JSON report output path",
    )
    return parser.parse_args()


def write_report(path: Path | None, payload: dict[str, Any]) -> None:
    if path is None:
        return
    out = path
    if not out.is_absolute():
        out = Path.cwd() / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def load_aliases(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

    aliases: dict[str, str] = {}
    for row in payload.get("aliases", []):
        if not isinstance(row, dict):
            continue
        alias = str(row.get("alias", "")).strip()
        canonical = str(row.get("canonical", "")).strip()
        if alias and canonical:
            aliases[alias] = canonical
    return aliases


def iter_manifest_files(repo_root: Path) -> list[Path]:
    patterns = [
        "plugins/*/aas-plugin.json",
        "plugins/*/manifest.json",
        "Merlin/plugins/*/manifest.json",
        "Maelstrom/plugins/*/manifest.json",
        "Library/plugins/*/manifest.json",
        "Workbench/plugins/*/manifest.json",
        "MyFortress/plugins/*/manifest.json",
        "AndroidApp/plugins/*/manifest.json",
    ]
    files: list[Path] = []
    for pattern in patterns:
        files.extend(sorted(repo_root.glob(pattern)))
    return files


def extract_capabilities(manifest: dict[str, Any]) -> list[str]:
    out: list[str] = []
    caps = manifest.get("capabilities")
    if not isinstance(caps, list):
        return out
    for cap in caps:
        if isinstance(cap, dict):
            name = cap.get("name")
            if isinstance(name, str) and name.strip():
                out.append(name.strip())
        elif isinstance(cap, str) and cap.strip():
            out.append(cap.strip())
    return out


def component_name(path: Path, manifest: dict[str, Any]) -> str:
    name = manifest.get("name")
    if isinstance(name, str) and name.strip():
        return name.strip()
    return path.parent.name


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    aliases_path = args.aliases if args.aliases.is_absolute() else repo_root / args.aliases
    aliases = load_aliases(aliases_path)

    manifests = iter_manifest_files(repo_root)

    total_caps = 0
    canonical_caps = 0
    non_canonical = 0
    alias_covered = 0
    unmapped: list[dict[str, str]] = []

    owners: dict[str, set[str]] = defaultdict(set)

    for mf in manifests:
        try:
            payload = json.loads(mf.read_text(encoding="utf-8"))
        except Exception:
            continue

        comp = component_name(mf, payload)
        for cap in extract_capabilities(payload):
            total_caps += 1
            owners[cap].add(comp)
            if CANONICAL_CAP_RE.match(cap):
                canonical_caps += 1
                continue

            non_canonical += 1
            if cap in aliases:
                alias_covered += 1
            else:
                unmapped.append(
                    {
                        "capability": cap,
                        "component": comp,
                        "manifest": str(mf.relative_to(repo_root)),
                    }
                )

    duplicates = {
        cap: sorted(list(comps)) for cap, comps in owners.items() if len(comps) > 1
    }

    report: dict[str, Any] = {
        "manifests_scanned": len(manifests),
        "aliases_loaded": len(aliases),
        "total_capabilities": total_caps,
        "canonical_capabilities": canonical_caps,
        "non_canonical_capabilities": non_canonical,
        "alias_covered_non_canonical": alias_covered,
        "unmapped_non_canonical": len(unmapped),
        "duplicate_capability_count": len(duplicates),
        "unmapped_examples": unmapped[:100],
        "duplicates": duplicates,
        "ok": True,
        "fail_reasons": [],
    }

    if args.max_unmapped >= 0 and len(unmapped) > args.max_unmapped:
        report["ok"] = False
        report["fail_reasons"].append(
            f"unmapped_non_canonical={len(unmapped)} exceeds max_unmapped={args.max_unmapped}"
        )

    if args.fail_on_duplicates and len(duplicates) > 0:
        report["ok"] = False
        report["fail_reasons"].append(
            f"duplicate_capability_count={len(duplicates)}"
        )

    write_report(args.json_out, report)

    print("capability-naming-validate")
    print(f"manifests_scanned: {report['manifests_scanned']}")
    print(f"aliases_loaded: {report['aliases_loaded']}")
    print(f"total_capabilities: {total_caps}")
    print(f"canonical_capabilities: {canonical_caps}")
    print(f"non_canonical_capabilities: {non_canonical}")
    print(f"alias_covered_non_canonical: {alias_covered}")
    print(f"unmapped_non_canonical: {len(unmapped)}")
    print(f"duplicate_capability_count: {len(duplicates)}")

    if len(unmapped) > 0:
        print("unmapped_examples:")
        for row in unmapped[:20]:
            print(f"- {row['capability']} :: {row['component']} ({row['manifest']})")

    if len(duplicates) > 0:
        print("duplicate_examples:")
        for cap, comps in list(sorted(duplicates.items()))[:20]:
            print(f"- {cap} :: {', '.join(comps)}")

    if report["ok"]:
        print("status: ok")
        return 0

    for reason in report["fail_reasons"]:
        print(f"- error: {reason}")
    print("status: failed")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
