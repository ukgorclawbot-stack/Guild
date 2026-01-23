"""Tests for Pipeline Stages Module (AAS-242)."""

import pytest
from core.pipeline_stages import (
    PipelineStageManager, StageStatus, StageResult
)


class TestPipelineStageManager:
    """Test PipelineStageManager functionality."""

    @pytest.fixture
    def manager(self):
        """Create stage manager instance."""
        return PipelineStageManager()

    def test_register_stage(self, manager):
        """Test registering a stage."""
        def handler(ctx):
            return "result"
        
        stage = manager.register_stage("stage1", handler)
        
        assert stage.name == "stage1"
        assert stage.handler is handler

    def test_register_multiple_stages(self, manager):
        """Test registering multiple stages."""
        for i in range(3):
            manager.register_stage(f"stage{i}", lambda ctx: f"result{i}")
        
        assert len(manager._stages) == 3

    def test_calculate_execution_order_no_dependencies(self, manager):
        """Test execution order with no dependencies."""
        manager.register_stage("stage1", lambda ctx: "a")
        manager.register_stage("stage2", lambda ctx: "b")
        manager.register_stage("stage3", lambda ctx: "c")
        
        order = manager.calculate_execution_order()
        
        assert len(order) == 3
        assert set(order) == {"stage1", "stage2", "stage3"}

    def test_calculate_execution_order_with_dependencies(self, manager):
        """Test execution order with dependencies."""
        manager.register_stage("stage1", lambda ctx: "a")
        manager.register_stage("stage2", lambda ctx: "b", dependencies=["stage1"])
        manager.register_stage("stage3", lambda ctx: "c", dependencies=["stage2"])
        
        order = manager.calculate_execution_order()
        
        assert order.index("stage1") < order.index("stage2")
        assert order.index("stage2") < order.index("stage3")

    def test_execute_successful_stage(self, manager):
        """Test executing a successful stage."""
        manager.register_stage("stage1", lambda ctx: "result")
        
        result = manager.execute_stage("stage1")
        
        assert result.status == StageStatus.SUCCESS
        assert result.output == "result"
        assert result.duration_ms > 0

    def test_execute_failing_stage(self, manager):
        """Test executing a failing stage."""
        def failing_handler(ctx):
            raise ValueError("Test error")
        
        manager.register_stage("stage1", failing_handler)
        
        result = manager.execute_stage("stage1")
        
        assert result.status == StageStatus.FAILED
        assert result.error is not None

    def test_execute_stage_with_retry(self, manager):
        """Test stage retry on failure."""
        call_count = [0]
        
        def retry_handler(ctx):
            call_count[0] += 1
            if call_count[0] < 2:
                raise ValueError("Try again")
            return "success"
        
        manager.register_stage("stage1", retry_handler, max_retries=2)
        result = manager.execute_stage("stage1")
        
        assert result.status == StageStatus.SUCCESS
        assert result.retry_count == 1

    def test_execute_pipeline_linear(self, manager):
        """Test executing linear pipeline."""
        results = []
        
        manager.register_stage("stage1", lambda ctx: results.append(1))
        manager.register_stage("stage2", lambda ctx: results.append(2), dependencies=["stage1"])
        manager.register_stage("stage3", lambda ctx: results.append(3), dependencies=["stage2"])
        
        pipeline_results = manager.execute_pipeline()
        
        assert len(pipeline_results) == 3
        assert all(r.status == StageStatus.SUCCESS for r in pipeline_results.values())

    def test_execute_pipeline_with_context(self, manager):
        """Test pipeline execution with context."""
        def handler(ctx):
            return ctx.get("value", "default")
        
        manager.register_stage("stage1", handler)
        
        context = {"value": "test_value"}
        results = manager.execute_pipeline(context=context)
        
        assert results["stage1"].output == "test_value"

    def test_execute_pipeline_stop_on_failure(self, manager):
        """Test pipeline stops on failure."""
        manager.register_stage("stage1", lambda ctx: "ok")
        manager.register_stage("stage2", lambda ctx: (_ for _ in ()).throw(ValueError("fail")))
        manager.register_stage("stage3", lambda ctx: "ok")
        
        results = manager.execute_pipeline(stop_on_failure=True)
        
        assert results["stage2"].status == StageStatus.FAILED
        assert results["stage3"].status == StageStatus.SKIPPED

    def test_execute_pipeline_dependency_failed(self, manager):
        """Test pipeline skips stages with failed dependencies."""
        manager.register_stage("stage1", lambda ctx: (_ for _ in ()).throw(ValueError("fail")))
        manager.register_stage("stage2", lambda ctx: "ok", dependencies=["stage1"])
        
        results = manager.execute_pipeline()
        
        assert results["stage2"].status == StageStatus.SKIPPED

    def test_get_stage_result(self, manager):
        """Test getting stage result."""
        manager.register_stage("stage1", lambda ctx: "result")
        manager.execute_stage("stage1")
        
        result = manager.get_stage_result("stage1")
        
        assert result is not None
        assert result.output == "result"

    def test_get_pipeline_summary(self, manager):
        """Test pipeline summary."""
        manager.register_stage("stage1", lambda ctx: "ok")
        manager.register_stage("stage2", lambda ctx: "ok")
        manager.execute_pipeline()
        
        summary = manager.get_pipeline_summary()
        
        assert summary["total_stages"] == 2
        assert summary["successful"] == 2
        assert summary["failed"] == 0

    def test_get_failed_stages(self, manager):
        """Test getting failed stages."""
        manager.register_stage("stage1", lambda ctx: "ok")
        manager.register_stage("stage2", lambda ctx: (_ for _ in ()).throw(ValueError("fail")))
        manager.execute_pipeline()
        
        failed = manager.get_failed_stages()
        
        assert "stage2" in failed

    def test_retry_failed_stages(self, manager):
        """Test retrying failed stages."""
        call_count = [0]
        
        def handler(ctx):
            call_count[0] += 1
            if call_count[0] == 1:
                raise ValueError("fail")
            return "ok"
        
        manager.register_stage("stage1", handler)
        manager.execute_stage("stage1")
        
        results = manager.retry_failed_stages()
        
        assert results["stage1"].status == StageStatus.SUCCESS

    def test_list_stages(self, manager):
        """Test listing stages."""
        manager.register_stage("stage1", lambda ctx: "ok", dependencies=["stage0"])
        manager.register_stage("stage2", lambda ctx: "ok", max_retries=5)
        
        stages = manager.list_stages()
        
        assert len(stages) == 2

    def test_clear_results(self, manager):
        """Test clearing results."""
        manager.register_stage("stage1", lambda ctx: "ok")
        manager.execute_stage("stage1")
        
        cleared = manager.clear_results()
        
        assert cleared == 1
        assert len(manager._results) == 0

    def test_stage_timeout_configuration(self, manager):
        """Test stage timeout configuration."""
        manager.register_stage("stage1", lambda ctx: "ok", timeout_seconds=30.0)
        
        stage = manager._stages["stage1"]
        assert stage.timeout_seconds == 30.0

    def test_stage_metadata(self, manager):
        """Test stage metadata."""
        manager.register_stage(
            "stage1",
            lambda ctx: "ok",
            metadata={"version": "1.0", "author": "test"}
        )
        
        stage = manager._stages["stage1"]
        assert stage.metadata["version"] == "1.0"

    def test_pipeline_summary_success_rate(self, manager):
        """Test success rate in summary."""
        manager.register_stage("stage1", lambda ctx: "ok")
        manager.register_stage("stage2", lambda ctx: "ok")
        manager.execute_pipeline()
        
        summary = manager.get_pipeline_summary()
        
        assert summary["success_rate"] == 100.0

    def test_nonexistent_stage_result(self, manager):
        """Test getting result for nonexistent stage."""
        result = manager.get_stage_result("nonexistent")
        
        assert result is None

    def test_skip_on_fail_strategy(self, manager):
        """Test skip_on_fail strategy."""
        manager.register_stage("stage1", lambda ctx: (_ for _ in ()).throw(ValueError("fail")))
        manager.register_stage(
            "stage2",
            lambda ctx: "ok",
            dependencies=["stage1"],
            skip_on_fail=True
        )
        
        results = manager.execute_pipeline()
        
        assert results["stage2"].status == StageStatus.SKIPPED
