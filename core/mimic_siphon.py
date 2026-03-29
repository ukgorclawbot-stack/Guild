"""Reusable scaffold generator for Mimic feature siphoning."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable


def _build_plugin_id(target_name: str) -> str:
    normalized = "_".join(target_name.lower().strip().split())
    return f"mimic_{normalized}"


def _default_logic(target_name: str) -> str:
    return (
        "# Converted logic\n"
        f"    print('Mimic: Executing {target_name}')\n"
        "    return True"
    )


async def siphon_feature(
    source_description: str,
    target_name: str,
    *,
    plugin_dir: str | Path = "plugins",
    master_adapter: bool = True,
    source_code: str | None = None,
    logic_extractor: Callable[[str, str], str] | None = None,
    master_adapter_root: str | Path = "tools/master_adapter",
) -> dict[str, Any]:
    plugin_id = _build_plugin_id(target_name)

    if master_adapter:
        adapter_root = Path(master_adapter_root)
        adapter_plugins = adapter_root / "plugins"
        adapter_plugins.mkdir(parents=True, exist_ok=True)
        converted_path = adapter_plugins / f"{plugin_id}_converted.py"

        logic = _default_logic(target_name)
        if source_code and logic_extractor is not None:
            logic = logic_extractor(source_code, target_name)

        converted_path.write_text(
            (
                f"def {plugin_id}_run(contract, log_file=None):\n"
                f"    {logic}\n\n"
                "def register_plugin():\n"
                f"    return \"{plugin_id}\", {plugin_id}_run\n"
            ),
            encoding="utf-8",
        )

        registry_path = adapter_root / "adapter_registry.json"
        if registry_path.exists():
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            registry.setdefault("plugins", {})
            registry["plugins"][plugin_id] = {
                "version": "0.1.0",
                "path": f"mimic/{target_name}",
                "converted": True,
                "capabilities": ["mimicry"],
                "priority": 3,
            }
            registry_path.write_text(json.dumps(registry, indent=2), encoding="utf-8")

        return {
            "status": "success",
            "plugin_id": plugin_id,
            "path": str(converted_path),
        }

    plugin_root = Path(plugin_dir)
    plugin_root.mkdir(parents=True, exist_ok=True)
    plugin_path = plugin_root / plugin_id
    plugin_path.mkdir(parents=True, exist_ok=True)

    manifest = {
        "pluginId": plugin_id,
        "name": target_name,
        "version": "0.1.0",
        "description": f"Mimicked feature: {source_description[:100]}...",
        "author": "AAS Mimic",
        "declaredCapabilities": ["Mimicry"],
        "entryPoint": "main.py",
    }
    (plugin_path / "plugin.manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    (plugin_path / "main.py").write_text(
        (
            f'"""\n{target_name} - Mimicked Plugin\n"""\n\n'
            "def run():\n"
            f'    print("Executing mimicked feature: {target_name}")\n\n'
            'if __name__ == "__main__":\n'
            "    run()\n"
        ),
        encoding="utf-8",
    )

    return {
        "status": "success",
        "plugin_id": plugin_id,
        "path": str(plugin_path),
    }
