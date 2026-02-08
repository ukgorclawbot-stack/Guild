"""Chimera automation adapter plugin."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional
import importlib

from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

MAELSTROM_CAPS = {
    "Start Maelstrom",
    "Stop Maelstrom",
    "Restart Maelstrom",
    "Handle Start",
    "Handle Stop",
    "Handle Status",
    "Handle Restart",
    "Handle Snapshot",
}

HOME_ASSISTANT_CAPS = {
    "Get Entity Status",
    "Toggle Device",
    "Run Automation",
    "Handle Home Gateway Update",
    "Handle Home Gateway Status",
}


class Plugin(UnifiedPluginBase):
    """Adapter that delegates to maelstrom and home_assistant plugins."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._maelstrom = None
        self._home_assistant = None

    async def _plugin_initialize(self) -> None:
        logger.info("Chimera automation adapter initialized")

    async def _plugin_start(self) -> None:
        logger.info("Chimera automation adapter started")

    async def _plugin_stop(self) -> None:
        logger.info("Chimera automation adapter stopped")

    async def _invoke(
        self, plugin_id: str, capability_name: str, payload: Dict[str, Any]
    ) -> Any:
        hub = self.hub
        if hub is None:
            raise RuntimeError("hub not available")
        # In-process hub.
        runtime = getattr(hub, "plugin_runtime", None)
        if runtime is not None:
            return await runtime.invoke_command(
                plugin_id, capability_name, args=payload
            )
        # Runtime plugin (HubClient from plugin_runner).
        plugins_client = getattr(hub, "plugins", None)
        if plugins_client is not None and hasattr(plugins_client, "invoke"):
            return await plugins_client.invoke(plugin_id, capability_name, args=payload)

        # Fallback: direct in-process import for lightweight test hubs.
        try:
            cache_attr = (
                "_home_assistant" if plugin_id == "home_assistant" else "_maelstrom"
            )
            target = getattr(self, cache_attr)
            if target is None:
                module = importlib.import_module(f"plugins.{plugin_id}.plugin")
                factory = getattr(module, "create_plugin", None)
                if callable(factory):
                    target = factory(hub)
                else:
                    cls = getattr(module, "Plugin", None)
                    if not callable(cls):
                        raise ImportError(
                            f"Missing Plugin in plugins.{plugin_id}.plugin"
                        )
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
            raise RuntimeError(f"target plugin missing capability handler: {plugin_id}")
        except Exception as exc:
            raise RuntimeError("hub plugin invoke not available") from exc

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}
        if capability_name in HOME_ASSISTANT_CAPS:
            return await self._invoke("home_assistant", capability_name, payload)
        elif capability_name in MAELSTROM_CAPS:
            return await self._invoke("maelstrom", capability_name, payload)
        else:
            lowered = capability_name.lower()
            if "home" in lowered or "entity" in lowered or "device" in lowered:
                return await self._invoke("home_assistant", capability_name, payload)
            else:
                return await self._invoke("maelstrom", capability_name, payload)

        # Unreachable.


__all__ = ["Plugin"]
