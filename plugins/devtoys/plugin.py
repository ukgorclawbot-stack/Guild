"""DevToys unified adapter plugin."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger

from core.config import AASConfig, load_config
from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

from .config import DevToysConfig
from .devtoys_plugin import DevToysPlugin


class Plugin(UnifiedPluginBase):
    """Adapter that wires the legacy DevToys implementation into the unified plugin system."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._impl: Optional[DevToysPlugin] = None
        self._enabled = False

    def _build_config(
        self, data: Optional[Dict[str, Any]] = None
    ) -> Optional[DevToysConfig]:
        config: AASConfig = getattr(self.hub, "config", None) or load_config(
            use_db=False
        )
        enabled = bool(getattr(config, "devtoys_enabled", False))
        sdk_path = getattr(config, "devtoys_sdk_path", None)
        if data:
            if "enabled" in data:
                enabled = bool(data.get("enabled"))
            if data.get("sdk_path"):
                sdk_path = data.get("sdk_path")
        if not enabled:
            return None
        if not sdk_path:
            logger.warning("DevToys SDK path not configured; set DEVTOYS_SDK_PATH")
            return None
        return DevToysConfig(
            enabled=enabled,
            sdk_path=Path(sdk_path),
            max_concurrent_tasks=data.get("max_concurrent_tasks", 5) if data else 5,
            timeout=data.get("timeout", 30) if data else 30,
            log_level=data.get("log_level", "INFO") if data else "INFO",
        )

    async def _plugin_initialize(self) -> None:
        cfg = self._build_config()
        if not cfg:
            self._enabled = False
            logger.warning("DevToys adapter initialized without configuration")
            return
        self._enabled = True
        self._impl = DevToysPlugin(cfg)
        logger.info("DevToys adapter initialized")

    async def _plugin_start(self) -> None:
        if self._impl:
            await self._impl.start()

    async def _plugin_stop(self) -> None:
        if self._impl:
            await self._impl.stop()

    async def _ensure_impl(
        self, data: Optional[Dict[str, Any]] = None
    ) -> Optional[DevToysPlugin]:
        if self._impl:
            return self._impl
        cfg = self._build_config(data)
        if not cfg:
            return None
        self._enabled = True
        self._impl = DevToysPlugin(cfg)
        return self._impl

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}
        action = str(payload.get("action") or payload.get("command") or "").lower()

        impl = await self._ensure_impl(payload)
        if not impl:
            return {
                "capability": capability_name,
                "status": "disabled",
                "message": "DevToys not configured (DEVTOYS_ENABLED/DEVTOYS_SDK_PATH)",
            }

        if action in {"start"}:
            await impl.start()
            return {"status": "started"}
        if action in {"stop"}:
            await impl.stop()
            return {"status": "stopped"}
        if action in {"perform_task", "task", "run"}:
            task_data = payload.get("data") or payload.get("task") or ""
            return await impl.perform_task(str(task_data))
        if action in {"run_task"}:
            task_name = payload.get("task_name") or payload.get("task") or "default"
            kwargs = payload.get("kwargs") or {}
            return await impl.run_task(str(task_name), **kwargs)
        if action in {"execute_batch", "batch"}:
            tasks = payload.get("task_names") or payload.get("tasks") or []
            return await impl.execute_batch(list(tasks))

        # Default passthrough
        return {
            "capability": capability_name,
            "status": "noop",
            "message": "No action specified for DevToys adapter",
            "timestamp": datetime.now().isoformat(),
        }


__all__ = ["Plugin"]
