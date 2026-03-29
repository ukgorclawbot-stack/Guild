from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core.uaf_tools import execute_workflow_dag, extract_incident_patterns
from core.plugin_manifest import load_manifest


class UAFToolsTests(unittest.TestCase):
    def test_uaf_tools_plugin_manifest_exposes_capabilities(self) -> None:
        manifest = load_manifest(Path("plugins/uaf_core_tools"))

        self.assertIsNotNone(manifest)
        capability_names = [cap["name"] for cap in manifest["capabilities"]]
        self.assertIn("uaf.workflow.execute_dag", capability_names)
        self.assertIn("uaf.patterns.extract", capability_names)

    def test_execute_workflow_dag_runs_dependencies(self) -> None:
        result = execute_workflow_dag(
            [
                {
                    "id": "task1",
                    "description": "Base task",
                    "task_type": "test",
                },
                {
                    "id": "task2",
                    "description": "Depends on task1",
                    "task_type": "test",
                    "depends_on": ["task1"],
                },
            ],
            config={"max_parallel": 2},
        )

        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(set(result["results"].keys()), {"task1", "task2"})
        self.assertEqual(
            [task["status"] for task in result["tasks"]],
            ["completed", "completed"],
        )

    def test_extract_incident_patterns_returns_serialized_patterns(self) -> None:
        now = datetime.now(timezone.utc)
        events = []
        for i in range(5):
            events.append(
                {
                    "event_id": f"evt-{i}",
                    "work_packet_id": "wpk-retry",
                    "event_type": "gate_failed",
                    "timestamp_utc": (
                        now + timedelta(seconds=i)
                    ).isoformat().replace("+00:00", "Z"),
                    "error_message": "retryable failure",
                }
            )

        result = extract_incident_patterns(events)

        self.assertTrue(result["ok"])
        self.assertGreaterEqual(result["count"], 1)
        pattern_types = {pattern["pattern_type"] for pattern in result["patterns"]}
        self.assertIn("retry_loop", pattern_types)
