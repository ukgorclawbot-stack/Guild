"""Penpot adapter plugin."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from loguru import logger

from core.config import AASConfig, load_config
from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

from .config import PenpotConfig
from .penpot_plugin import PenpotPlugin


class Plugin(UnifiedPluginBase):
    """Adapter that wires the Penpot client into the unified plugin system."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._impl: Optional[PenpotPlugin] = None
        self._enabled = False

    def _build_config(
        self, data: Optional[Dict[str, Any]] = None
    ) -> Optional[PenpotConfig]:
        cfg: AASConfig = getattr(self.hub, "config", None) or load_config(use_db=False)
        enabled = bool(getattr(cfg, "penpot_enabled", False))
        api_key = getattr(cfg, "penpot_api_key", None)
        api_url = (
            getattr(cfg, "penpot_api_url", None) or "https://design.penpot.app/api"
        )

        if data:
            if "enabled" in data:
                enabled = bool(data.get("enabled"))
            if data.get("api_key"):
                api_key = data.get("api_key")
            if data.get("api_url"):
                api_url = data.get("api_url")

        if not enabled:
            return None
        if api_key is None:
            logger.warning("Penpot API key missing; set PENPOT_API_KEY")
            return None
        if hasattr(api_key, "get_secret_value"):
            api_key_value = api_key.get_secret_value()
        else:
            api_key_value = str(api_key)

        return PenpotConfig(
            api_key=api_key_value,
            api_url=str(api_url),
            cache_enabled=bool(data.get("cache_enabled", True)) if data else True,
            cache_ttl=int(data.get("cache_ttl", 3600)) if data else 3600,
            sync_interval=int(data.get("sync_interval", 300)) if data else 300,
            max_retries=int(data.get("max_retries", 3)) if data else 3,
        )

    async def _plugin_initialize(self) -> None:
        cfg = self._build_config()
        if not cfg:
            self._enabled = False
            logger.warning("Penpot adapter initialized without configuration")
            return
        self._enabled = True
        self._impl = PenpotPlugin(cfg)
        logger.info("Penpot adapter initialized")

    async def _plugin_start(self) -> None:
        if self._impl:
            await self._impl.start()

    async def _plugin_stop(self) -> None:
        if self._impl:
            await self._impl.stop()

    async def _ensure_impl(
        self, data: Optional[Dict[str, Any]] = None
    ) -> Optional[PenpotPlugin]:
        if self._impl:
            return self._impl
        cfg = self._build_config(data)
        if not cfg:
            return None
        self._enabled = True
        self._impl = PenpotPlugin(cfg)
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
                "message": "Penpot not configured (PENPOT_ENABLED/PENPOT_API_KEY)",
            }

        if action in {"start"}:
            await impl.start()
            return {"status": "started"}
        if action in {"stop"}:
            await impl.stop()
            return {"status": "stopped"}
        if action in {"get_assets", "assets", "list"}:
            project_id = payload.get("project_id")
            assets = await impl.get_design_assets(project_id=project_id)
            return {"assets": assets}
        if action in {"update_asset", "update"}:
            asset_id = payload.get("asset_id")
            update_data = payload.get("data") or {}
            if not asset_id:
                return {"status": "error", "message": "asset_id required"}
            return await impl.update_design_asset(str(asset_id), dict(update_data))
        if action in {"sync"}:
            return {"success": await impl.sync_assets()}

        return {
            "capability": capability_name,
            "status": "noop",
            "message": "No action specified for Penpot adapter",
            "timestamp": datetime.now().isoformat(),
        }


__all__ = ["Plugin"]
