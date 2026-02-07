#!/usr/bin/env python3
"""CLI harness to run adapter plugins directly."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict

from core.managers import ManagerHub
from core.unified_plugin_system import PluginManifest, PluginType


def _load_manifest(plugin_dir: Path) -> PluginManifest:
    manifest_path = plugin_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"manifest.json not found in {plugin_dir}")

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    plugin_type_raw = data.get("plugin_type", "utility")
    try:
        plugin_type = PluginType(plugin_type_raw)
    except Exception:
        plugin_type = PluginType.UTILITY

    capabilities = data.get("capabilities") or ["General"]

    return PluginManifest(
        name=data.get("name") or plugin_dir.name,
        version=data.get("version") or "0.0.0",
        description=data.get("description") or "",
        plugin_type=plugin_type,
        capabilities=capabilities,
        dependencies=data.get("dependencies", []),
        git_repository=data.get("git_repository"),
        mimic_source=data.get("mimic_source"),
        chimera_parents=data.get("chimera_parents", []),
        author=data.get("author", "AAS"),
        entry_point=data.get("entry_point", "plugin.py"),
        config_schema=data.get("config_schema", {}),
        intelligence_enabled=data.get("intelligence_enabled", True),
        mesh_integration=data.get("mesh_integration", True),
    )


def _validate_plugin_name(plugin_name: str) -> bool:
    if not plugin_name:
        return False
    if plugin_name in {".", ".."}:
        return False
    if Path(plugin_name).name != plugin_name:
        return False
    if "/" in plugin_name or "\\" in plugin_name:
        return False
    return True


async def _run(
    plugin_name: str, capability: str, data: Dict[str, Any], context: Dict[str, Any]
) -> int:
    plugin_dir = Path("plugins") / plugin_name
    if not plugin_dir.exists():
        print(f"[ERROR] Plugin directory not found: {plugin_dir}")
        return 1

    manifest = _load_manifest(plugin_dir)
    plugin_path = plugin_dir / "plugin.py"
    if not plugin_path.exists():
        print(f"[ERROR] plugin.py not found in {plugin_dir}")
        return 1

    import importlib.util

    spec = importlib.util.spec_from_file_location(f"plugin_{plugin_name}", plugin_path)
    if not spec or not spec.loader:
        print("[ERROR] Failed to load plugin module")
        return 1

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[attr-defined]
    plugin_class = getattr(module, "Plugin", None)
    if plugin_class is None:
        print("[ERROR] Plugin class not found")
        return 1

    hub = ManagerHub.create()
    plugin = plugin_class(manifest, hub)
    await plugin.initialize()
    await plugin.start()

    context = dict(context)
    context.setdefault("capability", capability)
    result = await plugin.execute_capability(data, context)

    print(json.dumps(result, indent=2, default=str))

    await plugin.stop()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run an adapter plugin capability")
    parser.add_argument("--plugin", required=True, help="Plugin directory name")
    parser.add_argument("--capability", required=True, help="Capability name")
    parser.add_argument("--data", default="{}", help="JSON payload for data")
    parser.add_argument("--data-file", type=Path, help="Path to JSON data payload")
    parser.add_argument("--context", default="{}", help="JSON payload for context")
    parser.add_argument(
        "--context-file", type=Path, help="Path to JSON context payload"
    )
    args = parser.parse_args()

    if not _validate_plugin_name(args.plugin):
        print("[ERROR] Plugin name must be a single directory name")
        return 1

    def load_payload(raw_value: str, file_path: Path | None, label: str):
        if file_path:
            if not file_path.exists():
                print(f"[ERROR] {label} file not found: {file_path}")
                return None
            try:
                return json.loads(file_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                print(f"[ERROR] Invalid JSON in {label} file: {exc}")
                return None
        try:
            return json.loads(raw_value)
        except json.JSONDecodeError as exc:
            print(f"[ERROR] Invalid JSON for {label}: {exc}")
            return None

    data = load_payload(args.data, args.data_file, "--data")
    if data is None:
        return 1

    context = load_payload(args.context, args.context_file, "--context")
    if context is None:
        return 1

    return asyncio.run(_run(args.plugin, args.capability, data, context))


if __name__ == "__main__":
    sys.exit(main())
