from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import tomllib as _tomllib
except ImportError:  # pragma: no cover
    import tomli as _tomllib

tomllib = _tomllib


def load_manifest(path: Path) -> Optional[Dict[str, Any]]:
    if path.is_file() and path.suffix == ".py":
        path = path.parent
    manifest_path = path / "aas-plugin.json"
    if manifest_path.exists():
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    pyproject = path / "pyproject.toml"
    if not pyproject.exists():
        return None
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    project = data.get("project", {})
    entry_points = project.get("entry-points") or project.get("entry_points") or {}
    group = entry_points.get("aas.plugins") or {}
    if not group:
        return None
    tool_meta = data.get("tool", {}).get("aas", {}).get("plugin", {})
    entry_value = next(iter(group.values()))
    provides = tool_meta.get("provides", [])
    capabilities = [
        {
            "schemaName": "Capability",
            "schemaVersion": "1.0.0",
            "name": name,
            "version": "0.0.0",
            "description": "",
        }
        for name in provides
    ]
    return {
        "schemaName": "PluginManifest",
        "schemaVersion": "1.0.0",
        "name": tool_meta.get("id") or project.get("name") or path.name,
        "version": project.get("version") or "0.0.0",
        "description": project.get("description") or tool_meta.get("name", ""),
        "entry": entry_value,
        "type": tool_meta.get("type", "plugin"),
        "enabled": tool_meta.get("enabled", True),
        "capabilities": capabilities,
        "extensions": {"tool.aas.plugin": tool_meta},
    }
