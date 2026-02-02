"""Dance bot adapter plugin."""

from __future__ import annotations

from dataclasses import fields
from typing import Any, Dict, Optional

from loguru import logger

from core.config import AASConfig, load_config
from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

from plugins.game_automation.adapters.wizard import Wizard101Adapter
from plugins.game_automation.trainers.dance_game import DanceGameTrainer, DanceGameConfig


def _config_keys() -> set[str]:
    return {field.name for field in fields(DanceGameConfig)}


def _normalize_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not payload:
        return {}
    config_keys = _config_keys()
    normalized: Dict[str, Any] = {}
    for key, value in payload.items():
        if key == "reaction_offset":
            normalized["reaction_offset_ms"] = value
            continue
        if key in config_keys:
            normalized[key] = value
    return normalized


class Plugin(UnifiedPluginBase):
    """Adapter for the game_automation dance trainer."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._adapter: Optional[Wizard101Adapter] = None
        self._trainer: Optional[DanceGameTrainer] = None
        self._default_config = self._build_config({})

    def _resolve_base_config(self) -> Dict[str, Any]:
        config: AASConfig = getattr(self.hub, "config", None) or load_config(use_db=False)
        base: Dict[str, Any] = {}
        for attr in ("difficulty", "auto_retry", "max_retries", "reaction_offset_ms"):
            value = getattr(config, attr, None)
            if value is not None:
                base[attr] = value
        return base

    def _build_config(self, payload: Dict[str, Any]) -> DanceGameConfig:
        base = self._resolve_base_config()
        overrides = _normalize_payload(payload)
        return DanceGameConfig(**{**base, **overrides})

    def _ensure_adapter(self) -> Wizard101Adapter:
        if self._adapter is None:
            self._adapter = Wizard101Adapter(self.hub)
        return self._adapter

    def _ensure_trainer(self, payload: Dict[str, Any]) -> DanceGameTrainer:
        if self._trainer is None or not self._trainer.is_running:
            config = self._build_config(payload)
            self._trainer = DanceGameTrainer(config, self._ensure_adapter())
        return self._trainer

    async def _plugin_initialize(self) -> None:
        self._ensure_adapter()
        logger.info("DanceBot adapter initialized (game_automation trainer)")

    async def _plugin_start(self) -> None:
        logger.info("DanceBot adapter started")

    async def _plugin_stop(self) -> None:
        if self._trainer and self._trainer.is_running:
            await self._trainer.stop()
        logger.info("DanceBot adapter stopped")

    def _status_payload(self) -> Dict[str, Any]:
        trainer = self._trainer
        if not trainer:
            return {
                "running": False,
                "score": 0,
                "difficulty": self._default_config.difficulty,
                "auto_retry": self._default_config.auto_retry,
            }
        status = trainer.get_status()
        return {
            "running": trainer.is_running,
            "score": status.get("score", 0),
            "difficulty": trainer.config.difficulty,
            "auto_retry": trainer.config.auto_retry,
            "trainer": status,
        }

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}
        action = str(payload.get("action") or payload.get("command") or "status").lower()

        if action in {"start", "run"}:
            trainer = self._ensure_trainer(payload)
            if trainer.is_running:
                return {"success": False, "error": "Dance bot already running"}
            result = await trainer.start()
            return {**result, "difficulty": trainer.config.difficulty}
        if action in {"stop"}:
            if not self._trainer or not self._trainer.is_running:
                return {"success": False, "error": "Dance bot not running"}
            return await self._trainer.stop()
        if action in {"status"}:
            return self._status_payload()
        if action in {"calibrate"}:
            trainer = self._ensure_trainer(payload)
            return await trainer.calibrate()

        return {
            "capability": capability_name,
            "status": "noop",
            "message": "Unknown action for DanceBot adapter",
        }


__all__ = ["Plugin"]
