from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


SUBMODULES = ["Merlin", "MyFortress", "Maelstrom", "AndroidApp"]


def _load_schema(root: Path, relative_path: str) -> Dict[str, Any]:
    return json.loads((root / relative_path).read_text(encoding="utf-8"))


def _collect_manifests(root: Path) -> List[Path]:
    manifests = list(root.glob("plugins/*/aas-plugin.json"))
    for sub in SUBMODULES:
        candidate = root / sub / "aas-plugin.json"
        if candidate.exists():
            manifests.append(candidate)
    return manifests


def _validate_basic(manifest: Dict[str, Any]) -> List[str]:
    errors = []
    required = [
        "schemaName",
        "schemaVersion",
        "name",
        "version",
        "entry",
        "capabilities",
    ]
    for key in required:
        if key not in manifest:
            errors.append(f"Missing required field: {key}")
    if manifest.get("schemaName") != "PluginManifest":
        errors.append("schemaName must be PluginManifest")
    if not isinstance(manifest.get("capabilities"), list):
        errors.append("capabilities must be a list")
    return errors


def _validate_jsonschema(
    manifest: Dict[str, Any],
    manifest_schema: Dict[str, Any],
    capability_schema: Dict[str, Any],
) -> Tuple[List[str], List[str]]:
    try:
        import jsonschema
    except ImportError:
        return [], ["jsonschema not installed; skipped strict validation"]

    store = {
        manifest_schema.get("$id"): manifest_schema,
        capability_schema.get("$id"): capability_schema,
    }
    resolver = jsonschema.RefResolver.from_schema(manifest_schema, store=store)
    try:
        jsonschema.validate(
            instance=manifest, schema=manifest_schema, resolver=resolver
        )
        return [], []
    except jsonschema.ValidationError as exc:
        return [str(exc)], []


def _check_entry_path(manifest_path: Path, entry: str) -> Tuple[bool, str]:
    entry_path = (manifest_path.parent / entry).resolve()
    if entry_path.exists():
        return True, str(entry_path)
    return False, str(entry_path)


def run_harness(root: Path) -> Dict[str, Any]:
    manifests = _collect_manifests(root)
    manifest_schema = _load_schema(
        root, "contracts/schema/plugin-manifest.v1.schema.json"
    )
    capability_schema = _load_schema(root, "contracts/schema/capability.v1.schema.json")

    results = []
    for manifest_path in manifests:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        errors = _validate_basic(raw)
        schema_errors, warnings = _validate_jsonschema(
            raw, manifest_schema, capability_schema
        )
        errors.extend(schema_errors)
        entry_ok, entry_path = _check_entry_path(manifest_path, raw.get("entry", ""))

        results.append(
            {
                "path": str(manifest_path.relative_to(root)),
                "name": raw.get("name"),
                "version": raw.get("version"),
                "entry": raw.get("entry"),
                "entry_path": entry_path,
                "entry_exists": entry_ok,
                "errors": errors,
                "warnings": warnings,
            }
        )

    failures = [r for r in results if r["errors"] or not r["entry_exists"]]
    return {
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "total": len(results),
        "failures": len(failures),
        "results": results,
    }


def write_report(root: Path, report: Dict[str, Any]) -> None:
    reports_dir = root / "artifacts" / "handoff" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    json_path = reports_dir / "compatibility_report.json"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    md_lines = [
        "# Compatibility Harness Report",
        "",
        f"Generated: {report['generatedUtc']}",
        f"Total manifests: {report['total']}",
        f"Failures: {report['failures']}",
        "",
    ]
    for result in report["results"]:
        status = "OK" if not result["errors"] and result["entry_exists"] else "FAIL"
        md_lines.append(f"## {result['name']} ({status})")
        md_lines.append(f"- Path: `{result['path']}`")
        md_lines.append(f"- Entry: `{result['entry']}`")
        md_lines.append(f"- Entry exists: `{result['entry_exists']}`")
        if result.get("warnings"):
            md_lines.append("- Warnings:")
            for warning in result["warnings"]:
                md_lines.append(f"  - {warning}")
        if result["errors"]:
            md_lines.append("- Errors:")
            for err in result["errors"]:
                md_lines.append(f"  - {err}")
        md_lines.append("")

    (reports_dir / "compatibility_report.md").write_text(
        "\n".join(md_lines), encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="AAS compatibility harness")
    parser.add_argument("--root", default=None, help="Repository root (default: auto)")
    args = parser.parse_args()

    root = (
        Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[1]
    )
    report = run_harness(root)
    write_report(root, report)

    if report["failures"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
