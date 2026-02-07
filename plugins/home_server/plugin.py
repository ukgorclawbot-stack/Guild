"""Home server monitoring adapter plugin."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

from .monitor import SystemMonitor


class Plugin(UnifiedPluginBase):
    """Adapter for the home server monitor."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._monitor: Optional[SystemMonitor] = None

    async def _plugin_initialize(self) -> None:
        self._monitor = SystemMonitor()
        logger.info("Home server monitor initialized")

    async def _plugin_start(self) -> None:
        logger.info("Home server monitor started")

    async def _plugin_stop(self) -> None:
        logger.info("Home server monitor stopped")

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        if not self._monitor:
            self._monitor = SystemMonitor()

        payload = data if isinstance(data, dict) else {}
        action = str(payload.get("action") or payload.get("command") or "").lower()

        if action in {"stats", "get_stats", "metrics", "snapshot", "get"}:
            return self._monitor.get_stats()
        if action in {"health", "check", "check_health"}:
            return {
                "healthy": self._monitor.check_health(),
                "timestamp": datetime.now().isoformat(),
            }

        # Default: return stats
        return self._monitor.get_stats()


__all__ = ["Plugin"]
