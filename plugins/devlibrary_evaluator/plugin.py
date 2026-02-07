"""DevLibrary evaluator adapter plugin."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger

from core.managers import ManagerHub
from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

from guild.devlibrary_evaluator.evaluator import (
    DevLibraryEvaluatorPlugin,
    EvaluationConfig,
)


class Plugin(UnifiedPluginBase):
    """Adapter for the DevLibrary evaluator module."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._impl: Optional[DevLibraryEvaluatorPlugin] = None

    async def _plugin_initialize(self) -> None:
        hub = self.hub or ManagerHub.create()
        self._impl = DevLibraryEvaluatorPlugin(hub)
        logger.info("DevLibrary evaluator adapter initialized")

    async def _plugin_start(self) -> None:
        logger.info("DevLibrary evaluator adapter started")

    async def _plugin_stop(self) -> None:
        logger.info("DevLibrary evaluator adapter stopped")

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}
        action = str(
            payload.get("action") or payload.get("command") or "evaluate"
        ).lower()

        if not self._impl:
            hub = self.hub or ManagerHub.create()
            self._impl = DevLibraryEvaluatorPlugin(hub)

        if action in {"capabilities", "list"}:
            return {"capabilities": self._impl.get_capabilities()}

        if action in {"evaluate", "evaluate_workspace", "run"}:
            workspace = payload.get("workspace_path") or payload.get("workspace") or "."
            config = EvaluationConfig(
                workspace_path=Path(workspace),
                analyzers=payload.get("analyzers"),
                output_format=payload.get("output_format", "markdown"),
                output_path=(
                    Path(payload["output_path"]) if payload.get("output_path") else None
                ),
                quick_mode=bool(payload.get("quick_mode", False)),
                include_tasks=bool(payload.get("include_tasks", True)),
                master_roadmap_path=(
                    Path(payload["master_roadmap_path"])
                    if payload.get("master_roadmap_path")
                    else None
                ),
            )
            report = await self._impl.evaluate_workspace(config)
            return asdict(report)

        return {
            "capability": capability_name,
            "status": "noop",
            "message": "Unknown action for devlibrary_evaluator adapter",
        }


__all__ = ["Plugin"]
