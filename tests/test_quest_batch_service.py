from __future__ import annotations

import asyncio
import unittest
from pathlib import Path

from core.plugin_manifest import load_manifest
from core.quest_batch_service import QuestBatchToolService
from plugins.quest_batch_tool.plugin import register


class _FakeBatchRun:
    def __init__(self) -> None:
        self.quest_id = "quest-123"
        self.task_ids = ["task-1", "task-2"]
        self.batch_id = "batch-9"
        self.errors = []

    def as_dict(self) -> dict[str, object]:
        return {
            "quest_id": self.quest_id,
            "task_ids": list(self.task_ids),
            "batch_id": self.batch_id,
            "errors": list(self.errors),
        }


class _FakePipelineRun:
    def __init__(self) -> None:
        self.run_id = "run-42"
        self.goal = "stabilize queue"
        self.status = "queued"

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "goal": self.goal,
            "status": self.status,
        }


class _FakeIntegrationEngine:
    async def batch_quest(
        self,
        quest_id: str,
        *,
        include_non_queued: bool = False,
        dry_run: bool = False,
        max_tasks: int | None = None,
    ) -> _FakeBatchRun:
        assert quest_id == "quest-123"
        assert include_non_queued is True
        assert dry_run is True
        assert max_tasks == 5
        return _FakeBatchRun()

    async def run_pipeline(self, goal: str, **kwargs: object) -> _FakePipelineRun:
        assert goal == "stabilize queue"
        assert kwargs["task_type"] == "feature"
        return _FakePipelineRun()


class QuestBatchToolServiceTests(unittest.TestCase):
    def test_quest_batch_tool_manifest_exposes_capabilities(self) -> None:
        manifest = load_manifest(Path("plugins/quest_batch_tool"))

        self.assertIsNotNone(manifest)
        capability_names = [cap["name"] for cap in manifest["capabilities"]]
        self.assertIn("automation.batch_quest", capability_names)
        self.assertIn("automation.run_pipeline", capability_names)

    def test_service_batch_quest_serializes_integration_result(self) -> None:
        service = QuestBatchToolService(_FakeIntegrationEngine())

        result = asyncio.run(
            service.batch_quest(
                "quest-123",
                include_non_queued=True,
                dry_run=True,
                max_tasks=5,
            )
        )

        self.assertEqual(result["quest_id"], "quest-123")
        self.assertEqual(result["batch_id"], "batch-9")
        self.assertEqual(result["task_ids"], ["task-1", "task-2"])

    def test_plugin_routes_run_pipeline_requests(self) -> None:
        plugin = register(hub=type("Hub", (), {"integration_engine": _FakeIntegrationEngine()})())

        result = asyncio.run(
            plugin.run_pipeline(
                {
                    "goal": "stabilize queue",
                    "task_type": "feature",
                }
            )
        )

        self.assertEqual(result["run_id"], "run-42")
        self.assertEqual(result["goal"], "stabilize queue")


if __name__ == "__main__":
    unittest.main()
