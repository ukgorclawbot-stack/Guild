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


def _make_engine(tmp_dir: Path) -> IntegrationEngine:
    hub = DummyHub()
    engine = IntegrationEngine(hub)
    engine._pipeline_dir = tmp_dir
    return engine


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
