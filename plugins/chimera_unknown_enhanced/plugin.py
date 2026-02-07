"""Chimera unknown adapter plugin."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger

from core.config import load_config
from core.managers import ManagerHub
from core.unified_plugin_system import UnifiedPluginBase, PluginManifest

from core.ai_assistant import AIAssistant
from guild.devlibrary_evaluator.evaluator import (
    DevLibraryEvaluatorPlugin,
    EvaluationConfig,
)


class Plugin(UnifiedPluginBase):
    """Adapter that combines ai_assistant and devlibrary_evaluator."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._assistant: Optional[AIAssistant] = None
        self._evaluator: Optional[DevLibraryEvaluatorPlugin] = None

    async def _plugin_initialize(self) -> None:
        config = getattr(self.hub, "config", None) or load_config(use_db=False)
        self._assistant = AIAssistant(config=config, prefer_local=False)
        logger.info("Chimera unknown adapter initialized")

    async def _plugin_start(self) -> None:
        logger.info("Chimera unknown adapter started")

    async def _plugin_stop(self) -> None:
        logger.info("Chimera unknown adapter stopped")

    def _ensure_evaluator(self) -> DevLibraryEvaluatorPlugin:
        if self._evaluator is None:
            hub = self.hub or ManagerHub.create()
            self._evaluator = DevLibraryEvaluatorPlugin(hub)
        return self._evaluator

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        payload = data if isinstance(data, dict) else {}
        action = str(payload.get("action") or "").lower()

        if self._assistant is None:
            config = getattr(self.hub, "config", None) or load_config(use_db=False)
            self._assistant = AIAssistant(config=config, prefer_local=False)

        if capability_name == "chat":
            messages = payload.get("messages")
            if not messages:
                prompt = payload.get("prompt") or str(data)
                messages = [{"role": "user", "content": prompt}]
            return self._assistant.chat(messages)

        if capability_name == "strategy_generation":
            game_state = payload.get("game_state") or payload.get("state") or str(data)
            return self._assistant.generate_strategy(str(game_state))

        if capability_name == "research":
            query = payload.get("query") or payload.get("prompt") or str(data)
            include_web = bool(payload.get("include_web_search", True))
            include_code = bool(payload.get("include_code_analysis", False))
            image_paths = payload.get("image_paths")
            code_snippets = payload.get("code_snippets")
            output_format = payload.get("output_format", "markdown")
            max_sources = int(payload.get("max_sources", 3))

            return await self._assistant.research(
                query,
                include_web_search=include_web,
                include_code_analysis=include_code,
                image_paths=image_paths,
                code_snippets=code_snippets,
                max_sources=max_sources,
                output_format=output_format,
            )

        if action in {"evaluate", "evaluate_workspace"}:
            evaluator = self._ensure_evaluator()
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
            report = await evaluator.evaluate_workspace(config)
            return asdict(report)

        return {
            "capability": capability_name,
            "status": "noop",
            "message": "Unknown action for chimera_unknown_enhanced adapter",
            "timestamp": datetime.now().isoformat(),
        }


__all__ = ["Plugin"]
