from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _capability_from_name(name: str) -> Dict[str, Any]:
    return {
        "schemaName": "Capability",
        "schemaVersion": "1.0.0",
        "name": name,
        "version": "0.0.0",
        "description": "",
    }


def _normalize_capabilities(raw: Any) -> List[Dict[str, Any]]:
    if not raw:
        return []
    if isinstance(raw, list):
        normalized: List[Dict[str, Any]] = []
        for item in raw:
            if isinstance(item, dict):
                if item.get("name"):
                    normalized.append(item)
                continue
            name = str(item).strip()
            if name:
                normalized.append(_capability_from_name(name))
        return normalized
    return []


def _normalize_dependencies(raw: Any) -> Optional[List[Dict[str, Any]]]:
    if not raw:
        return None
    if isinstance(raw, list):
        normalized: List[Dict[str, Any]] = []
        for item in raw:
            if isinstance(item, dict):
                if item.get("name") and item.get("version"):
                    normalized.append(item)
                continue
            name = str(item).strip()
            if name:
                normalized.append({"type": "plugin", "name": name, "version": "0.0.0"})
        return normalized or None
    return None


def _select_manifest(plugin_dir: Path) -> Optional[Path]:
    for candidate in ("manifest.json", "plugin.manifest.json"):
        path = plugin_dir / candidate
        if path.exists():
            return path
    return None


def _build_aas_manifest(plugin_dir: Path, manifest: Dict[str, Any]) -> Dict[str, Any]:
    entry = manifest.get("entry") or manifest.get("entry_point") or manifest.get("path")
    entry = entry or "plugin.py"

    capabilities = _normalize_capabilities(manifest.get("capabilities", []))
    extensions: Dict[str, Any] = {"manifest.json": manifest}

    if not capabilities:
        capabilities = [_capability_from_name("General")]
        extensions["capabilities_autofilled"] = True

    payload: Dict[str, Any] = {
        "schemaName": "PluginManifest",
        "schemaVersion": "1.0.0",
        "name": manifest.get("name") or plugin_dir.name,
        "version": manifest.get("version") or "0.0.0",
        "description": manifest.get("description", ""),
        "entry": entry,
        "type": "plugin",
        "enabled": manifest.get("enabled", True),
        "capabilities": capabilities,
        "extensions": extensions,
    }

    if manifest.get("author"):
        payload["owner"] = manifest.get("author")
    if manifest.get("git_repository") or manifest.get("repository"):
        payload["repository"] = manifest.get("git_repository") or manifest.get(
            "repository"
        )
    if manifest.get("plugin_type"):
        extensions["legacy_plugin_type"] = manifest.get("plugin_type")
    if manifest.get("config_schema"):
        extensions["config_schema"] = manifest.get("config_schema")

    dependencies = _normalize_dependencies(manifest.get("dependencies"))
    if dependencies:
        payload["dependencies"] = dependencies

    return payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate aas-plugin.json from legacy manifest.json files."
    )
    parser.add_argument(
        "--root",
        default="plugins",
        help="Root directory containing plugin folders.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write aas-plugin.json files to disk.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing aas-plugin.json files.",
    )
    args = parser.parse_args()

    root = Path(args.root)
    if not root.exists():
        print(f"[ERROR] Plugin root not found: {root}")
        return 1

    updated = 0
    skipped = 0
    for plugin_dir in sorted(root.iterdir()):
        if not plugin_dir.is_dir():
            continue
        if (
            plugin_dir.name.startswith(".")
            or plugin_dir.name.startswith("_")
            or plugin_dir.name == "__pycache__"
        ):
            continue
        manifest_path = _select_manifest(plugin_dir)
        if not manifest_path:
            continue
        target_path = plugin_dir / "aas-plugin.json"
        if target_path.exists() and not args.force:
            skipped += 1
            continue
        manifest = _read_json(manifest_path)
        payload = _build_aas_manifest(plugin_dir, manifest)
        updated += 1
        if args.apply:
            target_path.write_text(
                json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            print(f"[OK] Wrote {target_path}")
        else:
            print(f"[DRY-RUN] Would write {target_path}")

    print(f"[INFO] Generated manifests: {updated}, skipped: {skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
