"""Service wrapper for exposing automation queueing tools outside the CLI."""

from __future__ import annotations

from enum import Enum
from typing import Any


def _serialize(value: Any) -> Any:
    if hasattr(value, "as_dict") and callable(value.as_dict):
        return value.as_dict()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    if isinstance(value, tuple):
        return [_serialize(item) for item in value]
    if hasattr(value, "__dict__"):
        return {
            key: _serialize(item)
            for key, item in vars(value).items()
            if not key.startswith("_")
        }
    return value


class QuestBatchToolService:
    def __init__(self, integration_engine: Any) -> None:
        self.integration_engine = integration_engine

    async def run_pipeline(
        self,
        goal: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        result = await self.integration_engine.run_pipeline(goal, **kwargs)
        return _serialize(result)

    async def batch_quest(
        self,
        quest_id: str,
        *,
        include_non_queued: bool = False,
        dry_run: bool = False,
        max_tasks: int | None = None,
    ) -> dict[str, Any]:
        result = await self.integration_engine.batch_quest(
            quest_id,
            include_non_queued=include_non_queued,
            dry_run=dry_run,
            max_tasks=max_tasks,
        )
        return _serialize(result)
