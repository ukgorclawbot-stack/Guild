"""Capability mapper plugin."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.plugin_manifest import load_manifest


class PluginCapabilityMapper:
    id = "plugin_capability_mapper"
    version = "0.1.0"
    capabilities = ["capability.map", "capability.preview", "capability.apply"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "capability.map": self.map,
            "capability.preview": self.preview,
            "capability.apply": self.apply,
        }

    def map(self, plugin_path: str) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        mappings = _infer_mappings(path)
        return {"ok": True, "mappings": mappings}

    def preview(self, plugin_path: str, mapping: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        inferred = _infer_mappings(path)
        final = dict(inferred)
        if mapping:
            final.update(mapping)
        capabilities = sorted({name for name in final.values() if name})
        return {"ok": True, "capabilities": capabilities, "mapping": final}

    def apply(self, plugin_path: str, mapping: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        preview = self.preview(plugin_path, mapping=mapping)
        if not preview.get("ok"):
            return preview
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        manifest = load_manifest(path) or {}
        manifest["capabilities"] = [
            {
                "schemaName": "Capability",
                "schemaVersion": "1.0.0",
                "name": name,
                "version": "1.0.0",
            }
            for name in preview["capabilities"]
        ]
        manifest_path = path / "aas-plugin.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return {"ok": True, "capabilities": preview["capabilities"]}


def _resolve_plugin_path(plugin_path: str) -> Optional[Path]:
    if not plugin_path:
        return None
    path = Path(plugin_path)
    if path.exists():
        return path
    candidate = Path("plugins") / plugin_path
    if candidate.exists():
        return candidate
    return None


def _infer_mappings(path: Path) -> Dict[str, str]:
    entry = path / "plugin.py"
    if not entry.exists():
        return {}
    text = entry.read_text(encoding="utf-8", errors="ignore")
    methods = re.findall(r"def (\w+)", text)
    excluded = {"__init__", "commands", "register"}
    mappings = {}
    for method in methods:
        if method in excluded or method.startswith("_"):
            continue
        mappings[method] = method.replace("_", ".")
    return mappings


def register(hub: Optional[Any] = None) -> PluginCapabilityMapper:
    logger.debug("Capability mapper loaded")
    return PluginCapabilityMapper(hub)
