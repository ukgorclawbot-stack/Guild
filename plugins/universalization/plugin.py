"""Universalization (Marionette) plugin for wrapping legacy plugins."""

from __future__ import annotations

from typing import Any, Dict, Optional

from loguru import logger


class UniversalizationPlugin:
    id = "universalization"
    version = "0.1.0"
    capabilities = [
        "universalization.status",
        "universalization.wrap",
        "universalization.preview_manifest",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.service = getattr(hub, "universalizer", None)

    def commands(self) -> Dict[str, Any]:
        return {
            "universalization.status": self.status,
            "universalization.wrap": self.wrap,
            "universalization.preview_manifest": self.preview_manifest,
        }

    def status(self) -> Dict[str, Any]:
        if not self.service:
            return {"ok": False, "error": "universalizer not available"}
        payload = self.service.status()
        return {"ok": True, **payload}

    def wrap(self, plugin_name: str) -> Dict[str, Any]:
        if not self.service or not self.hub:
            return {"ok": False, "error": "universalizer not available"}
        manager = getattr(self.hub, "plugin_manager", None)
        if manager is None:
            return {"ok": False, "error": "plugin manager not available"}
        record = manager._registry.get(plugin_name)
        if not record or record.instance is None:
            return {"ok": False, "error": f"plugin '{plugin_name}' not loaded"}
        record.instance = self.service.wrap_plugin(
            plugin_name, record.instance, record.manifest
        )
        logger.info(f"🧵 Manually universalized plugin: {plugin_name}")
        return {"ok": True, "plugin": plugin_name}

    def preview_manifest(self, plugin_name: str) -> Dict[str, Any]:
        if not self.service or not self.hub:
            return {"ok": False, "error": "universalizer not available"}
        manager = getattr(self.hub, "plugin_manager", None)
        if manager is None:
            return {"ok": False, "error": "plugin manager not available"}
        record = manager._registry.get(plugin_name)
        if not record or record.instance is None:
            return {"ok": False, "error": f"plugin '{plugin_name}' not loaded"}
        manifest = self.service.preview_manifest(
            plugin_name, record.instance, record.manifest
        )
        return {"ok": True, "manifest": manifest}


def register(hub: Optional[Any] = None) -> UniversalizationPlugin:
    return UniversalizationPlugin(hub)
