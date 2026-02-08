"""Dance bot adapter plugin."""

from __future__ import annotations

from typing import Any, Dict, Optional

from loguru import logger

from core.config import AASConfig, load_config
from core.unified_plugin_system import UnifiedPluginBase, PluginManifest


_DANCE_CONFIG_KEYS = {
    # MinigameConfig
    "enabled",
    "difficulty",
    "auto_retry",
    "max_retries",
    "reaction_offset_ms",
    "logging_enabled",
    # DanceGameConfig
    "detection_zone_start",
    "detection_zone_end",
    "pre_press_offset_ms",
    "hold_duration_ms",
    "arrows_per_round",
    "round_timeout_sec",
}


def _normalize_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not payload:
        return {}
    normalized: Dict[str, Any] = {}
    for key, value in payload.items():
        if key == "reaction_offset":
            normalized["reaction_offset_ms"] = value
            continue
        if key in _DANCE_CONFIG_KEYS:
            normalized[key] = value
    return normalized


class Plugin(UnifiedPluginBase):
    """Adapter for the game_automation dance trainer."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._default_payload = self._resolve_base_config()

    def _resolve_base_config(self) -> Dict[str, Any]:
        config: AASConfig = getattr(self.hub, "config", None) or load_config(
            use_db=False
        )
        base: Dict[str, Any] = {}
        for attr in ("difficulty", "auto_retry", "max_retries", "reaction_offset_ms"):
            value = getattr(config, attr, None)
            if value is not None:
                base[attr] = value
        return base

    async def _invoke_game_automation(
        self, command: str, payload: Dict[str, Any]
    ) -> Any:
        """Invoke the game_automation plugin without importing it."""

        hub = self.hub
        if hub is None:
            raise RuntimeError("hub not available")

        runtime = getattr(hub, "plugin_runtime", None)
        if runtime is not None:
            return await runtime.invoke_command(
                "game_automation", command, args=payload
            )

        plugins_client = getattr(hub, "plugins", None)
        if plugins_client is None or not hasattr(plugins_client, "invoke"):
            raise RuntimeError("hub plugin invoke not available")
        return await plugins_client.invoke("game_automation", command, args=payload)

    async def _plugin_initialize(self) -> None:
        logger.info("DanceBot adapter initialized (game_automation trainer)")

    async def _plugin_start(self) -> None:
        logger.info("DanceBot adapter started")

    async def _plugin_stop(self) -> None:
        logger.info("DanceBot adapter stopped")

    def _status_payload(self) -> Dict[str, Any]:
        return {
            "running": False,
            "score": 0,
            "difficulty": self._default_payload.get("difficulty", "easy"),
            "auto_retry": bool(self._default_payload.get("auto_retry", True)),
        }

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}
        action = str(
            payload.get("action") or payload.get("command") or "status"
        ).lower()

        merged = {**self._resolve_base_config(), **_normalize_payload(payload)}
        merged["name"] = "dance"

        if action in {"start", "run"}:
            difficulty = str(merged.get("difficulty") or "easy")
            merged["difficulty"] = difficulty
            return await self._invoke_game_automation("game.trainer.start", merged)
        if action in {"stop"}:
            return await self._invoke_game_automation(
                "game.trainer.stop", {"name": "dance"}
            )
        if action in {"status"}:
            try:
                result = await self._invoke_game_automation(
                    "game.trainer.status", {"name": "dance"}
                )
            except Exception:
                # Adapter plugins should degrade gracefully when running under
                # lightweight test hubs without runtime/plugin invocation.
                return self._status_payload()
            if isinstance(result, dict) and result.get("success") is False:
                return self._status_payload()
            return result
        if action in {"calibrate"}:
            return await self._invoke_game_automation(
                "game.trainer.calibrate", {"name": "dance"}
            )

        return {
            "capability": capability_name,
            "status": "noop",
            "message": "Unknown action for DanceBot adapter",
        }


__all__ = ["Plugin"]
