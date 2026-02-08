"""Chimera intelligence adapter plugin."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional
import importlib

from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

AUTOSCRAP_CAPS = {
    "Scrape Url",
    "Batch Scrape",
    "Scrape With Semaphore",
    "Get Learned Patterns",
    "Clear Cache",
}

SYSADMIN_CAPS = {
    "Get System Stats",
    "Check Health",
    "Run Maintenance",
}


class Plugin(UnifiedPluginBase):
    """Adapter that delegates to autoscrap_mimic and sysadmin plugins."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._autoscrap = None
        self._sysadmin = None

    async def _plugin_initialize(self) -> None:
        logger.info("Chimera intelligence adapter initialized")

    async def _plugin_start(self) -> None:
        logger.info("Chimera intelligence adapter started")

    async def _plugin_stop(self) -> None:
        logger.info("Chimera intelligence adapter stopped")

    async def _invoke(
        self, plugin_id: str, capability_name: str, payload: Dict[str, Any]
    ) -> Any:
        hub = self.hub
        if hub is None:
            raise RuntimeError("hub not available")
        runtime = getattr(hub, "plugin_runtime", None)
        if runtime is not None:
            return await runtime.invoke_command(
                plugin_id, capability_name, args=payload
            )
        plugins_client = getattr(hub, "plugins", None)
        if plugins_client is not None and hasattr(plugins_client, "invoke"):
            return await plugins_client.invoke(plugin_id, capability_name, args=payload)

        # Fallback: direct in-process import for lightweight test hubs.
        cache_attr = "_autoscrap" if plugin_id == "autoscrap_mimic" else "_sysadmin"
        target = getattr(self, cache_attr)
        if target is None:
            module = importlib.import_module(f"plugins.{plugin_id}.plugin")
            factory = getattr(module, "create_plugin", None)
            if callable(factory):
                target = factory(hub)
            else:
                cls = getattr(module, "Plugin", None)
                if not callable(cls):
                    raise RuntimeError("hub plugin invoke not available")
                try:
                    target = cls(hub=hub)
                except TypeError:
                    target = cls(hub)
            setattr(self, cache_attr, target)
            if hasattr(target, "initialize"):
                await target.initialize()

        if hasattr(target, "execute_capability"):
            return await target.execute_capability(
                payload, {"capability": capability_name}
            )
        if hasattr(target, "_execute_capability_impl"):
            return await target._execute_capability_impl(
                capability_name, payload, {"capability": capability_name}
            )
        raise RuntimeError("hub plugin invoke not available")

    def _resolve_hub_plugin(self, payload: Dict[str, Any]) -> Any:
        name = payload.get("plugin") or payload.get("name")
        if not name:
            return None
        manager = getattr(self.hub, "plugin_manager", None)
        if manager:
            return manager.get_plugin(name)
        return None

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}

        if capability_name in AUTOSCRAP_CAPS:
            target_plugin = "autoscrap_mimic"
        elif capability_name in SYSADMIN_CAPS:
            target_plugin = "sysadmin"
        else:
            lowered = capability_name.lower()
            if "scrape" in lowered or "pattern" in lowered:
                target_plugin = "autoscrap_mimic"
            elif "system" in lowered or "health" in lowered:
                target_plugin = "sysadmin"
            else:
                target_plugin = ""

        if capability_name in {"Get Plugin", "Get Merlin Plugin"}:
            plugin = self._resolve_hub_plugin(payload)
            if plugin is None:
                return {"status": "error", "message": "Plugin not found"}
            return {"plugin": getattr(plugin, "name", None) or str(plugin)}

        if not target_plugin:
            return {
                "capability": capability_name,
                "status": "noop",
                "message": "No delegation target for capability",
            }

        try:
            return await self._invoke(target_plugin, capability_name, payload)
        except Exception as exc:
            logger.warning(f"Chimera intelligence delegation failed: {exc}")
            return {
                "capability": capability_name,
                "status": "error",
                "message": str(exc),
                "timestamp": datetime.now().isoformat(),
            }


__all__ = ["Plugin"]
