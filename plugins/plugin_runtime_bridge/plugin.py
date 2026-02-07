"""Runtime bridge plugin."""

from __future__ import annotations

import asyncio
from typing import Any, Dict, Optional

from loguru import logger


class PluginRuntimeBridge:
    id = "plugin_runtime_bridge"
    version = "0.1.0"
    capabilities = ["runtime.list", "runtime.invoke", "runtime.health"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "runtime.list": self.list_runtime,
            "runtime.invoke": self.invoke,
            "runtime.health": self.health,
        }

    def list_runtime(self) -> Dict[str, Any]:
        runtime = _get_runtime(self.hub)
        if runtime is None:
            return {"ok": False, "error": "runtime not available"}
        return {
            "ok": True,
            "installed": runtime.list_installed(),
            "running": runtime.list_running(),
        }

    async def invoke(
        self,
        plugin_id: str,
        command: str,
        args: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        runtime = _get_runtime(self.hub)
        if runtime is None:
            return {"ok": False, "error": "runtime not available"}
        result = await runtime.invoke_command(plugin_id, command, args or {})
        return {"ok": True, "result": result}

    def health(self, plugin_id: Optional[str] = None) -> Dict[str, Any]:
        runtime = _get_runtime(self.hub)
        if runtime is None:
            return {"ok": False, "error": "runtime not available"}
        if plugin_id:
            return {"ok": True, "status": runtime.describe_plugin(plugin_id)}
        return {
            "ok": True,
            "running": runtime.list_running(),
            "installed": runtime.list_installed(),
        }


def _get_runtime(hub: Optional[Any]):
    if not hub or not hasattr(hub, "plugin_runtime"):
        return None
    return hub.plugin_runtime


def register(hub: Optional[Any] = None) -> PluginRuntimeBridge:
    logger.debug("Runtime bridge loaded")
    return PluginRuntimeBridge(hub)
