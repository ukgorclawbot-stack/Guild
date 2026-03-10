import asyncio
import tempfile
from pathlib import Path

from core.automation.integration_engine import (
    IntegrationEngine,
    PipelineRun,
    PipelineStatus,
    StageResult,
)


class DummyHub:
    def __init__(self) -> None:
        self.events = None


class _Secret:
    def __init__(self, value: str) -> None:
        self._value = value

    def get_secret_value(self) -> str:
        return self._value


class DummyConfig:
    def __init__(self) -> None:
        self.openai_api_key = _Secret("test-key")


class DummyUnifiedBatch:
    async def create_batch(self, tasks, description, intelligent=True):
        _ = tasks, description, intelligent
        return {
            "submitted_batches": [
                {"batch_id": "B-U1"},
                {"batch_id": "B-U2"},
            ],
            "optimization_used": True,
        }


class DummyBatchManager:
    async def batch_multiple_tasks(self, tasks):
        _ = tasks
        return "B-LEGACY"

    def supports_batch_api(self):
        return True


class DummyTasks:
    def __init__(self) -> None:
        self.batch_manager = None


def _make_engine(tmp_dir: Path) -> IntegrationEngine:
    hub = DummyHub()
    engine = IntegrationEngine(hub)
    engine._pipeline_dir = tmp_dir
    return engine


def test_submit_tasks_for_batch_prefers_unified_batch():
    with tempfile.TemporaryDirectory() as tmp:
        hub = DummyHub()
        hub.unified_batch = DummyUnifiedBatch()
        hub.batch_manager = DummyBatchManager()

        engine = IntegrationEngine(hub)
        engine._pipeline_dir = Path(tmp)

        tasks = [{"id": "T-001", "title": "Task"}]
        batch_ids = asyncio.run(
            engine._submit_tasks_for_batch(tasks, description="integration test")
        )

        assert batch_ids == ["B-U1", "B-U2"]


def test_run_batch_stage_end_to_end_with_unified_batch():
    with tempfile.TemporaryDirectory() as tmp:
        hub = DummyHub()
        hub.unified_batch = DummyUnifiedBatch()
        hub.batch_manager = DummyBatchManager()
        hub.tasks = DummyTasks()
        hub.config = DummyConfig()

        engine = IntegrationEngine(hub)
        engine._pipeline_dir = Path(tmp)

        run = PipelineRun(
            run_id="run-e2e",
            goal="Batch goal",
            status=PipelineStatus.BATCHING,
            current_stage="batch",
            quest_id="Q-1",
            task_ids=["T-1", "T-2"],
            metadata={"batch": True},
        )

        engine._collect_quest_tasks = lambda _quest_id: [
            {"id": "T-1", "title": "Task 1"},
            {"id": "T-2", "title": "Task 2"},
        ]

        result = asyncio.run(engine._run_batch_stage(run))
        assert result.status == "success"
        assert run.batch_ids == ["B-U1", "B-U2"]
        assert result.output["batch_ids"] == ["B-U1", "B-U2"]


def test_poll_batch_status_uses_unified_batch_monitor():
    class PollUnifiedBatch:
        async def monitor_batch(self, _batch_id):
            return {
                "batch_id": "B-U1",
                "status": "completed",
                "request_counts": {"total": 2, "completed": 2, "failed": 0, "pending": 0},
                "metadata": {},
                "raw": {"status": "completed"},
            }

    hub = DummyHub()
    hub.unified_batch = PollUnifiedBatch()
    hub.config = DummyConfig()

    engine = IntegrationEngine(hub)
    result = asyncio.run(
        engine._poll_batch_status("B-U1", poll_interval_s=0.01, timeout_s=0.1)
    )
    assert result["batch_id"] == "B-U1"
    assert result["status"]["status"] == "completed"


def _base_run(run_id: str, metadata: dict) -> PipelineRun:
    return PipelineRun(
        run_id=run_id,
        goal="Test goal",
        status=PipelineStatus.QUEUED,
        current_stage="queued",
        quest_id="Q-001",
        task_ids=["T-001"],
        batch_ids=["B-001"],
        metadata=metadata,
        stage_results=[
            StageResult(stage="decompose", status="success"),
            StageResult(stage="batch", status="success"),
        ],
    )


def test_resume_pipeline_runs_validate_stage():
    with tempfile.TemporaryDirectory() as tmp:
        engine = _make_engine(Path(tmp))
        metadata = {
            "batch": True,
            "wait_for_batch": False,
            "implement": False,
            "validate": True,
            "deploy": False,
            "notify": False,
        }
        run = _base_run("run-validate", metadata)
        engine.pipeline_runs[run.run_id] = run
        engine.register_stage_handler(
            "validate",
            lambda _: StageResult(
                stage="validate", status="success", output={"ok": True}
            ),
        )

        result = asyncio.run(engine.resume_pipeline(run.run_id))
        assert result.status == PipelineStatus.COMPLETED
        assert any(
            stage.stage == "validate" and stage.status == "success"
            for stage in result.stage_results
        )


def test_resume_pipeline_runs_implement_handler():
    with tempfile.TemporaryDirectory() as tmp:
        engine = _make_engine(Path(tmp))
        metadata = {
            "batch": True,
            "wait_for_batch": False,
            "implement": True,
            "validate": False,
            "deploy": False,
            "notify": False,
        }
        run = _base_run("run-implement", metadata)
        engine.pipeline_runs[run.run_id] = run
        engine.register_stage_handler(
            "implement",
            lambda _: StageResult(
                stage="implement", status="success", output={"implemented": True}
            ),
        )

        result = asyncio.run(engine.resume_pipeline(run.run_id))
        assert result.status == PipelineStatus.COMPLETED
        assert any(
            stage.stage == "implement" and stage.status == "success"
            for stage in result.stage_results
        )


def test_resume_pipeline_skips_failed_without_force():
    with tempfile.TemporaryDirectory() as tmp:
        engine = _make_engine(Path(tmp))
        metadata = {
            "batch": True,
            "wait_for_batch": False,
            "implement": False,
            "validate": False,
            "deploy": False,
            "notify": False,
        }
        run = _base_run("run-failed", metadata)
        run.status = PipelineStatus.FAILED
        run.current_stage = "failed"
        engine.pipeline_runs[run.run_id] = run

        result = asyncio.run(engine.resume_pipeline(run.run_id))
        assert result.status == PipelineStatus.FAILED
        assert result.current_stage == "failed"


def test_pause_pipeline_sets_status():
    with tempfile.TemporaryDirectory() as tmp:
        engine = _make_engine(Path(tmp))
        metadata = {
            "batch": True,
            "wait_for_batch": False,
            "implement": False,
            "validate": False,
            "deploy": False,
            "notify": False,
        }
        run = _base_run("run-paused", metadata)
        engine.pipeline_runs[run.run_id] = run

        result = asyncio.run(engine.pause_pipeline(run.run_id, reason="hold"))
        assert result.status == PipelineStatus.PAUSED
        assert result.current_stage == "paused"
        assert result.metadata.get("paused_reason") == "hold"
