from __future__ import annotations

import asyncio
import unittest
from pathlib import Path

from core.cli_automation_service import CLIAutomationService
from core.plugin_manifest import load_manifest
from plugins.cli_automation_services.plugin import register


class _FakePipelineRun:
    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self.goal = "stabilize queue"
        self.status = "queued"
        self.quest_id = "quest-1"
        self.task_ids = ["task-1"]
        self.batch_ids = ["batch-1"]
        self.stage_results = []
        self.errors = []

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "goal": self.goal,
            "status": self.status,
            "quest_id": self.quest_id,
            "task_ids": list(self.task_ids),
            "batch_ids": list(self.batch_ids),
            "stage_results": list(self.stage_results),
            "errors": list(self.errors),
        }


class _FakeBatchRun:
    def as_dict(self) -> dict[str, object]:
        return {
            "quest_id": "quest-123",
            "task_ids": ["task-1", "task-2"],
            "batch_id": "batch-9",
            "errors": [],
        }


class _FakeIntegrationEngine:
    async def run_pipeline(self, goal: str, **kwargs: object) -> _FakePipelineRun:
        assert goal == "stabilize queue"
        assert kwargs["task_type"] == "feature"
        return _FakePipelineRun("run-42")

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

    async def resume_pipeline(self, run_id: str, *, force: bool = False) -> _FakePipelineRun:
        assert run_id == "run-42"
        assert force is True
        return _FakePipelineRun("run-42")


class _FakeMeta:
    def __init__(self, name: str, path: str) -> None:
        self.name = name
        self.path = Path(path)


class _FakeRegistry:
    def __init__(self, plugins: list[_FakeMeta]) -> None:
        self._plugins = plugins

    def iter_registered(self):
        for plugin in self._plugins:
            yield plugin.name, plugin


class CLIAutomationServiceTests(unittest.TestCase):
    def test_cli_automation_manifest_exposes_capabilities(self) -> None:
        manifest = load_manifest(Path("plugins/cli_automation_services"))

        self.assertIsNotNone(manifest)
        capability_names = [cap["name"] for cap in manifest["capabilities"]]
        self.assertIn("automation.run_pipeline", capability_names)
        self.assertIn("automation.batch_quest", capability_names)
        self.assertIn("automation.resume_pipeline", capability_names)
        self.assertIn("plugins.validate", capability_names)

    def test_service_serializes_resume_pipeline(self) -> None:
        service = CLIAutomationService(_FakeIntegrationEngine())

        result = asyncio.run(service.resume_pipeline("run-42", force=True))

        self.assertEqual(result["run_id"], "run-42")
        self.assertEqual(result["quest_id"], "quest-1")

    def test_service_validates_plugins_with_report_details(self) -> None:
        fake_plugins = [
            _FakeMeta("demo", "/tmp/demo"),
            _FakeMeta("broken", "/tmp/broken"),
        ]

        def fake_registry() -> list[_FakeMeta]:
            return fake_plugins

        def fake_report(path: Path):
            if path.name == "demo":
                return (
                    {
                        "name": "demo",
                        "version": "1.0.0",
                        "description": "ok",
                        "capabilities": [{"name": "demo.run"}],
                    },
                    [],
                    [],
                )
            return (None, [], [])

        service = CLIAutomationService(
            _FakeIntegrationEngine(),
            plugin_registry_loader=fake_registry,
            manifest_report_loader=fake_report,
        )

        result = service.validate_plugins()

        self.assertEqual(result["count"], 2)
        self.assertEqual(result["plugins"][0]["status"], "valid")
        self.assertEqual(result["plugins"][1]["status"], "missing_manifest")

    def test_plugin_routes_batch_and_validate_requests(self) -> None:
        fake_plugins = [_FakeMeta("demo", "/tmp/demo")]

        def fake_registry() -> list[_FakeMeta]:
            return fake_plugins

        def fake_report(path: Path):
            return (
                {
                    "name": "demo",
                    "version": "1.0.0",
                    "description": "ok",
                    "capabilities": [],
                },
                [],
                [],
            )

        hub = type("Hub", (), {"integration_engine": _FakeIntegrationEngine()})()
        plugin = register(
            hub=hub,
            plugin_registry_loader=fake_registry,
            manifest_report_loader=fake_report,
        )

        batch_result = asyncio.run(
            plugin.batch_quest(
                {
                    "quest_id": "quest-123",
                    "include_non_queued": True,
                    "dry_run": True,
                    "max_tasks": 5,
                }
            )
        )
        validate_result = plugin.validate_plugins({})

        self.assertEqual(batch_result["batch_id"], "batch-9")
        self.assertEqual(validate_result["count"], 1)

    def test_service_accepts_registry_objects_with_iter_registered(self) -> None:
        registry = _FakeRegistry([_FakeMeta("demo", "/tmp/demo")])

        def fake_registry() -> _FakeRegistry:
            return registry

        def fake_report(path: Path):
            return (
                {
                    "name": path.name,
                    "version": "1.0.0",
                    "description": "ok",
                    "capabilities": [{"name": "demo.run"}],
                },
                [],
                [],
            )

        service = CLIAutomationService(
            _FakeIntegrationEngine(),
            plugin_registry_loader=fake_registry,
            manifest_report_loader=fake_report,
        )

        result = service.validate_plugins()

        self.assertEqual(result["count"], 1)
        self.assertEqual(result["plugins"][0]["name"], "demo")
        self.assertEqual(result["plugins"][0]["status"], "valid")


if __name__ == "__main__":
    unittest.main()
