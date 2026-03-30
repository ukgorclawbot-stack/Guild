"""Expose automation queueing tools as Guild plugin capabilities."""

from __future__ import annotations

from typing import Any

from core.quest_batch_service import QuestBatchToolService


class QuestBatchToolPlugin:
    id = "quest_batch_tool"
    version = "0.1.0"
    capabilities = [
        "automation.batch_quest",
        "automation.run_pipeline",
        "automation.tools.health",
    ]

    def __init__(self, hub: Any | None = None) -> None:
        self.hub = hub

    def commands(self) -> dict[str, Any]:
        return {
            "automation.batch_quest": self.batch_quest,
            "automation.run_pipeline": self.run_pipeline,
            "automation.tools.health": self.health,
        }

    def health(self) -> dict[str, Any]:
        return {
            "ok": True,
            "plugin": self.id,
            "version": self.version,
        }

    def _service(self) -> QuestBatchToolService:
        integration_engine = getattr(self.hub, "integration_engine", None)
        if integration_engine is None:
            raise RuntimeError("hub.integration_engine is required")
        return QuestBatchToolService(integration_engine)

    async def batch_quest(self, request: dict[str, Any]) -> dict[str, Any]:
        return await self._service().batch_quest(
            str(request.get("quest_id") or ""),
            include_non_queued=bool(request.get("include_non_queued", False)),
            dry_run=bool(request.get("dry_run", False)),
            max_tasks=request.get("max_tasks"),
        )

    async def run_pipeline(self, request: dict[str, Any]) -> dict[str, Any]:
        goal = str(request.get("goal") or "").strip()
        if not goal:
            return {"error": "goal is required"}

        return await self._service().run_pipeline(
            goal,
            priority=str(request.get("priority") or "medium"),
            task_type=str(request.get("task_type") or "feature"),
            batch=bool(request.get("batch", True)),
            wait_for_batch=bool(request.get("wait_for_batch", False)),
            propose=bool(request.get("propose", False)),
            implement=bool(request.get("implement", False)),
            poll_interval_s=float(request.get("poll_interval", 300.0)),
            timeout_s=float(request.get("timeout", 3600.0)),
        )


def register(hub: Any | None = None) -> QuestBatchToolPlugin:
    return QuestBatchToolPlugin(hub)
