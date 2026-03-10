"""Test suite for UnifiedBatch system."""

import asyncio
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from core.unified_batch import UnifiedBatch, UnifiedBatchRun


@dataclass
class MockStatus:
    status: str = "in_progress"


class MockFileContent:
    def __init__(self, text: str):
        self.text = text


class MockFilesAPI:
    def __init__(self, jsonl_text: str):
        self._jsonl_text = jsonl_text

    def content(self, _file_id: str):
        return MockFileContent(self._jsonl_text)


class MockBatchesAPI:
    def retrieve(self, _batch_id: str):
        class Obj:
            output_file_id = "file-test"

        return Obj()


class MockClient:
    def __init__(self, jsonl_text: str):
        self.files = MockFilesAPI(jsonl_text)
        self.batches = MockBatchesAPI()


class MockBatchManager:
    def __init__(self):
        self.client = MockClient(
            json.dumps(
                {
                    "custom_id": "T-1",
                    "response": {
                        "status_code": 200,
                        "body": {"choices": [{"message": {"content": "done"}}]},
                    },
                }
            )
        )

    async def submit_batch_intelligently(self, tasks, description, strategy, priority, deadline, metadata):
        _ = description, strategy, priority, deadline, metadata
        return {
            "submitted_batches": [
                {"batch_id": "batch-int-1", "task_count": len(tasks), "group_number": 1}
            ],
            "optimization_used": True,
        }

    async def submit_batch(self, requests, description, metadata):
        _ = requests, description, metadata
        return "batch-std-1"

    def _convert_tasks_to_requests(self, tasks):
        return [{"custom_id": t.get("id", "unknown")} for t in tasks]

    def get_batch_status(self, batch_id):
        return {
            "id": batch_id,
            "status": "completed",
            "request_counts": {"total": 1, "completed": 1, "failed": 0},
            "metadata": {"source": "mock"},
        }


class MockHub:
    def __init__(self):
        self.batch_manager = MockBatchManager()


def test_unified_batch_create_and_monitor(tmp_path: Path):
    hub = MockHub()
    ub = UnifiedBatch(hub=hub, workspace_root=tmp_path)

    tasks = [{"id": "T-1", "title": "task one"}, {"id": "T-2", "title": "task two"}]

    result = asyncio.run(
        ub.create_batch(
            tasks=tasks,
            description="test intelligent",
            metadata={"suite": "unified_batch"},
            intelligent=True,
        )
    )

    assert result["optimization_used"] is True
    runs = ub.list_runs()
    assert len(runs) == 1
    assert runs[0]["provider_batch_id"] == "batch-int-1"

    monitored = asyncio.run(ub.monitor_batch("batch-int-1"))
    assert monitored["status"] == "completed"

    print("✅ create_batch + monitor_batch working")


def test_unified_batch_standard_submission(tmp_path: Path):
    hub = MockHub()
    ub = UnifiedBatch(hub=hub, workspace_root=tmp_path)

    tasks = [{"id": "T-3", "title": "task three"}]
    result = asyncio.run(
        ub.create_batch(
            tasks=tasks,
            description="test standard",
            intelligent=False,
        )
    )

    assert result["batch_id"] == "batch-std-1"
    assert result["status"] == "submitted"
    print("✅ standard create_batch working")


def test_unified_batch_retrieve_and_parse(tmp_path: Path):
    hub = MockHub()
    ub = UnifiedBatch(hub=hub, workspace_root=tmp_path)

    retrieved = asyncio.run(ub.retrieve_results("batch-int-1"))
    assert retrieved["records_count"] == 1

    parsed = ub.parse_results("batch-int-1")
    assert parsed["summary"]["successful_items"] == 1
    assert parsed["status"] == "success"

    print("✅ retrieve_results + parse_results working")


def test_unified_batch_cleanup(tmp_path: Path):
    hub = MockHub()
    ub = UnifiedBatch(hub=hub, workspace_root=tmp_path)

    # Seed an old run file
    run = UnifiedBatchRun(
        run_id="ub-old-1",
        provider_batch_id="batch-old",
        description="old run",
        task_count=1,
        status="submitted",
    )
    ub._persist_run(run)

    run_file = ub.runs_dir / "ub-old-1.json"
    assert run_file.exists()

    old_ts = time.time() - (26 * 3600)
    os.utime(run_file, (old_ts, old_ts))

    cleanup = ub.auto_cleanup(max_age_hours=24)
    assert cleanup["removed_run_files"] >= 1

    print("✅ auto_cleanup working")


def test_unified_batch_status(tmp_path: Path):
    hub = MockHub()
    ub = UnifiedBatch(hub=hub, workspace_root=tmp_path)

    status = ub.get_status()
    assert status["type"] == "UnifiedBatch"
    assert status["version"] == "1.0.0"

    print("✅ get_status working")


def run_all_tests():
    from tempfile import TemporaryDirectory

    print("\n🧪 Testing UnifiedBatch System\n")

    with TemporaryDirectory() as tmp_dir:
        base = Path(tmp_dir)
        test_unified_batch_create_and_monitor(base)
        test_unified_batch_standard_submission(base)
        test_unified_batch_retrieve_and_parse(base)
        test_unified_batch_cleanup(base)
        test_unified_batch_status(base)

    print("\n✅ All UnifiedBatch tests passed!\n")


if __name__ == "__main__":
    run_all_tests()
