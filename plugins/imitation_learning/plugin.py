"""Imitation learning adapter plugin."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from loguru import logger

from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

from .recorder import StateActionRecorder


class Plugin(UnifiedPluginBase):
    """Adapter for the imitation learning recorder."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._recorder: Optional[StateActionRecorder] = None

    async def _plugin_initialize(self) -> None:
        self._recorder = StateActionRecorder()
        logger.info("Imitation learning recorder initialized")

    async def _plugin_start(self) -> None:
        logger.info("Imitation learning recorder started")

    async def _plugin_stop(self) -> None:
        logger.info("Imitation learning recorder stopped")

    def _ensure_recorder(
        self, session_name: Optional[str] = None
    ) -> StateActionRecorder:
        if self._recorder is None or (
            session_name and self._recorder.session_name != session_name
        ):
            self._recorder = StateActionRecorder(session_name=session_name or "default")
        return self._recorder

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}
        action = str(payload.get("action") or payload.get("command") or "").lower()
        session_name = payload.get("session_name") or payload.get("session")
        recorder = self._ensure_recorder(session_name)

        if action in {"start", "start_recording"}:
            recorder.start_recording()
            return {"recording": True, "session": recorder.session_name}
        if action in {"record", "record_step"}:
            state = payload.get("state") or payload.get("state_snapshot") or {}
            act = payload.get("action_data") or payload.get("action") or {}
            recorder.record_step(state, act)
            return {"recording": recorder.recording, "count": len(recorder.data)}
        if action in {"stop", "stop_recording"}:
            save_path = (
                payload.get("save_path")
                or payload.get("path")
                or "scripts/imitation_data.json"
            )
            recorder.stop_recording(save_path=str(save_path))
            return {"recording": False, "saved_to": str(save_path)}
        if action in {"status"}:
            return {
                "recording": recorder.recording,
                "session": recorder.session_name,
                "count": len(recorder.data),
                "timestamp": datetime.now().isoformat(),
            }

        return {
            "capability": capability_name,
            "status": "noop",
            "message": "No action specified for imitation learning adapter",
        }


__all__ = ["Plugin"]
