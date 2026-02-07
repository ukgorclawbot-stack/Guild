"""
Local Agent Host Plugin.

Starts the local agent HTTP/WS host when loaded by the unified plugin system.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Dict, Optional

from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest, PluginType


class Plugin(UnifiedPluginBase):
    """Local agent host plugin implementation."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._server = None
        self._thread: Optional[threading.Thread] = None
        self._host: Optional[str] = None
        self._port: Optional[int] = None
        self._last_error: Optional[str] = None
        logger.info("🔌 Local agent host plugin created")

    async def _plugin_initialize(self) -> None:
        logger.info("🚀 Initializing local agent host plugin")
        logger.success("✅ Local agent host plugin initialized")

    async def _plugin_start(self) -> None:
        logger.info("▶️ Starting local agent host plugin")
        await self._start_host({}, {})
        logger.success("🚀 Local agent host plugin started")

    async def _plugin_stop(self) -> None:
        logger.info("⏹️ Stopping local agent host plugin")
        await self._stop_host({}, {})
        logger.success("✅ Local agent host plugin stopped")

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        handlers = {
            "Start Host": self._start_host,
            "Stop Host": self._stop_host,
            "Get Status": self._get_status,
        }
        handler = handlers.get(capability_name)
        if not handler:
            raise ValueError(f"Unknown capability: {capability_name}")
        return await handler(data, context)

    async def _start_host(self, data: Any, context: Dict[str, Any]) -> Dict[str, Any]:
        if self._thread and self._thread.is_alive():
            return self._status_payload()
        try:
            from .server import DEFAULT_HOST, DEFAULT_PORT, create_app, load_config
            import uvicorn
        except Exception as exc:  # pragma: no cover - dependency import guard
            self._last_error = str(exc)
            logger.error(f"❌ Local agent host dependencies missing: {exc}")
            return self._status_payload()

        config = load_config()
        self._host = config.host or DEFAULT_HOST
        self._port = config.port or DEFAULT_PORT
        uv_config = uvicorn.Config(
            create_app(), host=self._host, port=self._port, log_level="info"
        )
        self._server = uvicorn.Server(uv_config)
        self._thread = threading.Thread(
            target=self._server.run,
            name="local-agent-host",
            daemon=True,
        )
        self._thread.start()
        time.sleep(0.2)
        return self._status_payload()

    async def _stop_host(self, data: Any, context: Dict[str, Any]) -> Dict[str, Any]:
        if self._server:
            self._server.should_exit = True
        if self._thread:
            self._thread.join(timeout=3)
        return self._status_payload()

    async def _get_status(self, data: Any, context: Dict[str, Any]) -> Dict[str, Any]:
        return self._status_payload()

    def _status_payload(self) -> Dict[str, Any]:
        running = bool(self._thread and self._thread.is_alive())
        return {
            "running": running,
            "host": self._host,
            "port": self._port,
            "error": self._last_error,
        }


def create_plugin(hub=None) -> Plugin:
    manifest = PluginManifest(
        name="local_agent_host",
        version="1.0.0",
        description="Local agent host with HTTP/WS API, LM Studio proxy, and tool execution",
        plugin_type=PluginType.UTILITY,
        capabilities=["Start Host", "Stop Host", "Get Status"],
        dependencies=[],
        intelligence_enabled=True,
        mesh_integration=True,
    )
    return Plugin(manifest, hub)


def register(hub):
    return create_plugin(hub)
