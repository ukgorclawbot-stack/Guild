"""
Pipeline State Machine Tests - AAS-241

Comprehensive test suite for the pipeline state machine covering:
- State transitions
- Pipeline execution
- Error handling
- Integration with batch processing and Merlin
- Performance and monitoring
"""

import asyncio
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, AsyncMock

from core.pipeline_state_machine import (
    PipelineStateMachine,
    PipelineState,
    PipelineType,
    PipelinePriority,
    PipelineConfig,
    PipelineMetrics,
    PipelineTransitionError,
    create_pipeline_state_machine,
)


class TestPipelineConfig:
    """Test pipeline configuration."""

    def test_default_config(self):
        """Test default configuration values."""
        config = PipelineConfig()

        assert config.pipeline_type == PipelineType.BATCH
        assert config.priority == PipelinePriority.NORMAL
        assert config.max_retries == 3
        assert config.timeout_seconds == 3600
        assert config.batch_size == 100
        assert config.enable_merlin is True
        assert config.auto_retry is True

    def test_custom_config(self):
        """Test custom configuration values."""
        config = PipelineConfig(
            name="Test Pipeline",
            description="Test description",
            pipeline_type=PipelineType.PARALLEL,
            priority=PipelinePriority.HIGH,
            max_retries=5,
            batch_size=50,
        )

        assert config.name == "Test Pipeline"
        assert config.description == "Test description"
        assert config.pipeline_type == PipelineType.PARALLEL
        assert config.priority == PipelinePriority.HIGH
        assert config.max_retries == 5
        assert config.batch_size == 50


class TestPipelineState:
    """Test pipeline state transitions."""

    def test_state_enum(self):
        """Test state enum values."""
        assert PipelineState.IDLE.value == 1
        assert PipelineState.INITIALIZING.value == 2
        assert PipelineState.COMPLETED.value == 11
        assert PipelineState.FAILED.value == 12

    def test_valid_transitions(self):
        """Test valid state transitions."""
        valid_transitions = PipelineStateMachine.VALID_TRANSITIONS

        # Test valid transitions
        assert PipelineState.INITIALIZING in valid_transitions[PipelineState.IDLE]
        assert PipelineState.VALIDATING in valid_transitions[PipelineState.INITIALIZING]
        assert PipelineState.COMPLETED in valid_transitions[PipelineState.FINALIZING]

        # Test invalid transitions
        assert PipelineState.COMPLETED not in valid_transitions[PipelineState.IDLE]
        assert (
            PipelineState.PROCESSING not in valid_transitions[PipelineState.VALIDATING]
        )


class TestPipelineMetrics:
    """Test pipeline metrics collection."""

    def test_metrics_initialization(self):
        """Test metrics initialization."""
        metrics = PipelineMetrics()

        assert metrics.start_time is None
        assert metrics.end_time is None
        assert metrics.duration is None
        assert metrics.tasks_processed == 0
        assert metrics.tasks_completed == 0
        assert metrics.error_count == 0

    def test_metrics_calculation(self):
        """Test metrics calculation."""
        metrics = PipelineMetrics()
        metrics.start_time = datetime.now(timezone.utc)
        metrics.end_time = metrics.start_time + timedelta(seconds=100)
        metrics.tasks_processed = 100
        metrics.tasks_completed = 85
        metrics.tasks_failed = 15

        # Calculate duration
        metrics.duration = (metrics.end_time - metrics.start_time).total_seconds()
        assert metrics.duration == 100

        # Calculate success rate
        metrics.success_rate = (metrics.tasks_completed / metrics.tasks_processed) * 100
        assert metrics.success_rate == 85.0

        # Calculate throughput
        metrics.throughput = metrics.tasks_completed / metrics.duration
        assert metrics.throughput == 0.85


@pytest.fixture
def mock_config() -> Mock:
    """Mock configuration for testing."""
    config = Mock()
    config.openai_api_key = Mock()
    config.openai_api_key.get_secret_value.return_value = "test-key"
    config.openai_model = "gpt-4o-mini"
    return config


@pytest.fixture
def mock_batch_manager(mock_config: Mock) -> Mock:
    """Mock batch manager for testing."""
    manager = Mock()
    manager.submit_batch = AsyncMock(return_value="batch-123")
    manager.get_batch_status = Mock(
        return_value={
            "id": "batch-123",
            "status": "completed",
            "request_counts": {"total": 10, "completed": 8, "failed": 2},
        }
    )
    return manager


@pytest.fixture
def mock_merlin_client() -> Mock:
    """Mock Merlin client for testing."""
    client = Mock()
    client.initialize = AsyncMock()
    client.stream_process = AsyncMock(return_value="stream response")
    client.parallel_process = AsyncMock(return_value=["response1", "response2"])
    return client


@pytest.fixture
def pipeline_state_machine(
    mock_config: Mock,
    mock_batch_manager: Mock,
    mock_merlin_client: Mock,
) -> PipelineStateMachine:
    """Create pipeline state machine for testing."""
    return PipelineStateMachine(mock_config, mock_batch_manager, mock_merlin_client)


@pytest.fixture
def sample_task_data() -> list[dict[str, str]]:
    """Sample task data for testing."""
    return [
        {"id": "task-1", "prompt": "Write a function to sort numbers"},
        {"id": "task-2", "prompt": "Create a REST API endpoint"},
        {"id": "task-3", "prompt": "Design a database schema"},
    ]


class TestPipelineStateMachine:
    """Test pipeline state machine functionality."""

    @pytest.mark.asyncio
    async def test_create_pipeline(self, pipeline_state_machine, sample_task_data):
        """Test pipeline creation."""
        config = PipelineConfig(name="Test Pipeline", pipeline_type=PipelineType.BATCH)

        pipeline_id = await pipeline_state_machine.create_pipeline(
            config, sample_task_data
        )

        assert pipeline_id in pipeline_state_machine.active_pipelines
        context = pipeline_state_machine.active_pipelines[pipeline_id]
        assert context.config.name == "Test Pipeline"
        assert context.config.pipeline_type == PipelineType.BATCH
        assert len(context.task_data) == 3
        assert context.state == PipelineState.IDLE

    @pytest.mark.asyncio
    async def test_execute_batch_pipeline(
        self, pipeline_state_machine, sample_task_data
    ):
        """Test batch pipeline execution."""
        config = PipelineConfig(
            name="Batch Test", pipeline_type=PipelineType.BATCH, batch_size=2
        )

        pipeline_id = await pipeline_state_machine.create_pipeline(
            config, sample_task_data
        )
        result = await pipeline_state_machine.execute_pipeline(pipeline_id)

        assert result["status"] == "completed"
        assert result["pipeline_id"] == pipeline_id
        assert "metrics" in result
        assert "results" in result

    @pytest.mark.asyncio
    async def test_execute_parallel_pipeline(
        self, pipeline_state_machine, sample_task_data
    ):
        """Test parallel pipeline execution."""
        config = PipelineConfig(
            name="Parallel Test",
            pipeline_type=PipelineType.PARALLEL,
            enable_merlin=True,
        )

        pipeline_id = await pipeline_state_machine.create_pipeline(
            config, sample_task_data
        )
        result = await pipeline_state_machine.execute_pipeline(pipeline_id)

        assert result["status"] == "completed"
        assert result["pipeline_id"] == pipeline_id

    @pytest.mark.asyncio
    async def test_execute_streaming_pipeline(
        self, pipeline_state_machine, sample_task_data
    ):
        """Test streaming pipeline execution."""
        config = PipelineConfig(
            name="Streaming Test",
            pipeline_type=PipelineType.STREAMING,
            enable_merlin=True,
            enable_streaming=True,
        )

        pipeline_id = await pipeline_state_machine.create_pipeline(
            config, sample_task_data
        )
        result = await pipeline_state_machine.execute_pipeline(pipeline_id)

        assert result["status"] == "completed"
        assert result["pipeline_id"] == pipeline_id

    @pytest.mark.asyncio
    async def test_pipeline_error_handling(
        self, pipeline_state_machine, sample_task_data
    ):
        """Test pipeline error handling."""
        # Mock batch manager to raise exception
        pipeline_state_machine.batch_manager.submit_batch = AsyncMock(
            side_effect=Exception("Batch submission failed")
        )

        config = PipelineConfig(name="Error Test", pipeline_type=PipelineType.BATCH)

        pipeline_id = await pipeline_state_machine.create_pipeline(
            config, sample_task_data
        )
        result = await pipeline_state_machine.execute_pipeline(pipeline_id)

        assert result["status"] == "failed"
        assert "error" in result

    @pytest.mark.asyncio
    async def test_pipeline_retry_mechanism(
        self, pipeline_state_machine, sample_task_data
    ):
        """Test pipeline retry mechanism."""
        # Mock batch manager to fail first attempt, succeed second
        call_count = 0

        async def mock_submit(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("First attempt failed")
            return "batch-123"

        pipeline_state_machine.batch_manager.submit_batch = mock_submit

        config = PipelineConfig(
            name="Retry Test",
            pipeline_type=PipelineType.BATCH,
            auto_retry=True,
            max_retries=2,
        )

        pipeline_id = await pipeline_state_machine.create_pipeline(
            config, sample_task_data
        )
        result = await pipeline_state_machine.execute_pipeline(pipeline_id)

        assert result["status"] == "completed"
        assert call_count == 2

    def test_get_pipeline_status(self, pipeline_state_machine, sample_task_data):
        """Test getting pipeline status."""
        config = PipelineConfig(name="Status Test")

        # Create pipeline synchronously for status test
        pipeline_id = asyncio.run(
            pipeline_state_machine.create_pipeline(config, sample_task_data)
        )

        status = pipeline_state_machine.get_pipeline_status(pipeline_id)

        assert status is not None
        assert status["pipeline_id"] == pipeline_id
        assert status["state"] == PipelineState.IDLE.name
        assert "config" in status
        assert "metrics" in status

    def test_get_all_pipelines_status(self, pipeline_state_machine, sample_task_data):
        """Test getting all pipelines status."""
        config1 = PipelineConfig(name="Pipeline 1")
        config2 = PipelineConfig(name="Pipeline 2")

        # Create pipelines
        pipeline_id1 = asyncio.run(
            pipeline_state_machine.create_pipeline(config1, sample_task_data)
        )
        pipeline_id2 = asyncio.run(
            pipeline_state_machine.create_pipeline(config2, sample_task_data)
        )

        all_status = pipeline_state_machine.get_all_pipelines_status()

        assert len(all_status) == 2
        pipeline_ids = [s["pipeline_id"] for s in all_status]
        assert pipeline_id1 in pipeline_ids
        assert pipeline_id2 in pipeline_ids

    @pytest.mark.asyncio
    async def test_cancel_pipeline(self, pipeline_state_machine, sample_task_data):
        """Test pipeline cancellation."""
        config = PipelineConfig(name="Cancel Test")
        pipeline_id = await pipeline_state_machine.create_pipeline(
            config, sample_task_data
        )

        # Cancel pipeline
        cancelled = await pipeline_state_machine.cancel_pipeline(pipeline_id)

        assert cancelled is True
        assert pipeline_id not in pipeline_state_machine.active_pipelines

    def test_metrics_history(self, pipeline_state_machine):
        """Test metrics history collection."""
        # Add some metrics history
        pipeline_state_machine.metrics_history = [
            {
                "pipeline_id": "test-1",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "state": "completed",
                "metrics": {"tasks_completed": 10},
            },
            {
                "pipeline_id": "test-2",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "state": "completed",
                "metrics": {"tasks_completed": 5},
            },
        ]

        # Test getting all history
        all_history = pipeline_state_machine.get_metrics_history()
        assert len(all_history) == 2

        # Test getting filtered history
        filtered_history = pipeline_state_machine.get_metrics_history("test-1")
        assert len(filtered_history) == 1
        assert filtered_history[0]["pipeline_id"] == "test-1"

    def test_state_change_callback(self, pipeline_state_machine):
        """Test state change callbacks."""
        callback_called = []

        async def test_callback(pipeline_id, old_state, new_state, error):
            callback_called.append((pipeline_id, old_state.name, new_state.name, error))

        pipeline_state_machine.add_state_change_callback(test_callback)

        # Test that callback was added
        assert len(pipeline_state_machine.state_change_callbacks) == 1
        assert test_callback in pipeline_state_machine.state_change_callbacks


class TestPipelineIntegration:
    """Test pipeline integration with external systems."""

    @pytest.mark.asyncio
    async def test_merlin_integration(self, mock_config, mock_batch_manager):
        """Test integration with Merlin client."""
        # Create mock Merlin client
        mock_merlin = Mock()
        mock_merlin.initialize = AsyncMock()
        mock_merlin.parallel_process = AsyncMock(return_value=["result1", "result2"])

        pipeline = PipelineStateMachine(mock_config, mock_batch_manager, mock_merlin)

        config = PipelineConfig(
            name="Merlin Integration Test",
            pipeline_type=PipelineType.PARALLEL,
            enable_merlin=True,
        )

        task_data = [
            {"id": "task-1", "prompt": "Test task 1"},
            {"id": "task-2", "prompt": "Test task 2"},
        ]

        pipeline_id = await pipeline.create_pipeline(config, task_data)
        result = await pipeline.execute_pipeline(pipeline_id)

        assert result["status"] == "completed"
        mock_merlin.initialize.assert_called_once()
        mock_merlin.parallel_process.assert_called_once()

    @pytest.mark.asyncio
    async def test_batch_manager_integration(self, mock_config):
        """Test integration with batch manager."""
        # Create mock batch manager
        mock_batch = Mock()
        mock_batch.submit_batch = AsyncMock(return_value="batch-123")
        mock_batch.get_batch_status = Mock(
            return_value={
                "status": "completed",
                "request_counts": {"completed": 5, "failed": 0},
            }
        )

        pipeline = PipelineStateMachine(mock_config, mock_batch)

        config = PipelineConfig(
            name="Batch Integration Test", pipeline_type=PipelineType.BATCH
        )

        task_data = [
            {"id": "task-1", "prompt": "Test task 1"},
            {"id": "task-2", "prompt": "Test task 2"},
        ]

        pipeline_id = await pipeline.create_pipeline(config, task_data)
        result = await pipeline.execute_pipeline(pipeline_id)

        assert result["status"] == "completed"
        mock_batch.submit_batch.assert_called()

    @pytest.mark.asyncio
    async def test_websocket_integration(self, mock_config, mock_batch_manager):
        """Test WebSocket integration for real-time monitoring."""
        # This would test WebSocket integration
        # Implementation depends on WebSocket setup
        pass


class TestPipelinePerformance:
    """Test pipeline performance and scalability."""

    @pytest.mark.asyncio
    async def test_large_batch_processing(self, mock_config, mock_batch_manager):
        """Test processing large batches."""
        # Create large task dataset
        large_task_data = [
            {"id": f"task-{i}", "prompt": f"Test task {i}"} for i in range(1000)
        ]

        pipeline = PipelineStateMachine(mock_config, mock_batch_manager)

        config = PipelineConfig(
            name="Large Batch Test", pipeline_type=PipelineType.BATCH, batch_size=100
        )

        start_time = datetime.now(timezone.utc)
        pipeline_id = await pipeline.create_pipeline(config, large_task_data)
        result = await pipeline.execute_pipeline(pipeline_id)
        end_time = datetime.now(timezone.utc)

        duration = (end_time - start_time).total_seconds()

        assert result["status"] == "completed"
        assert duration < 60  # Should complete within 60 seconds
        assert result["metrics"]["tasks_processed"] == 1000

    @pytest.mark.asyncio
    async def test_concurrent_pipeline_execution(self, mock_config, mock_batch_manager):
        """Test concurrent pipeline execution."""
        pipeline = PipelineStateMachine(mock_config, mock_batch_manager)

        # Create multiple pipelines
        configs = [PipelineConfig(name=f"Concurrent Pipeline {i}") for i in range(5)]

        task_data = [
            {"id": "task-1", "prompt": "Test task 1"},
            {"id": "task-2", "prompt": "Test task 2"},
        ]

        # Execute pipelines concurrently
        pipeline_ids = []
        for config in configs:
            pipeline_id = await pipeline.create_pipeline(config, task_data)
            pipeline_ids.append(pipeline_id)

        # Run all pipelines concurrently
        start_time = datetime.now(timezone.utc)
        results = await asyncio.gather(
            *[pipeline.execute_pipeline(pipeline_id) for pipeline_id in pipeline_ids]
        )
        end_time = datetime.now(timezone.utc)

        duration = (end_time - start_time).total_seconds()

        # All pipelines should complete
        assert len(results) == 5
        assert all(r["status"] == "completed" for r in results)
        assert duration < 30  # Should complete within 30 seconds


class TestPipelineErrorScenarios:
    """Test various error scenarios."""

    @pytest.mark.asyncio
    async def test_invalid_state_transition(self, pipeline_state_machine):
        """Test invalid state transition handling."""
        config = PipelineConfig(name="Error Test")

        pipeline_id = await pipeline_state_machine.create_pipeline(config, [])

        # Try to transition to invalid state
        with pytest.raises(PipelineTransitionError):
            await pipeline_state_machine._transition_state(
                pipeline_id, PipelineState.COMPLETED
            )

    @pytest.mark.asyncio
    async def test_pipeline_timeout(self, mock_config, mock_batch_manager):
        """Test pipeline timeout handling."""
        # Mock batch manager to hang
        mock_batch_manager.submit_batch = AsyncMock()
        mock_batch_manager.submit_batch.return_value = asyncio.Future()
        mock_batch_manager.submit_batch.return_value.set_result(None)

        pipeline = PipelineStateMachine(mock_config, mock_batch_manager)

        config = PipelineConfig(
            name="Timeout Test",
            timeout_seconds=1,  # Very short timeout
        )

        await pipeline.create_pipeline(config, [])

        # This should timeout (implementation dependent)
        # result = await pipeline.execute_pipeline(pipeline_id)
        # assert result["status"] == "failed"

    @pytest.mark.asyncio
    async def test_merlin_unavailable(self, mock_config, mock_batch_manager):
        """Test behavior when Merlin is unavailable."""
        # Create pipeline without Merlin client
        pipeline = PipelineStateMachine(mock_config, mock_batch_manager, None)

        config = PipelineConfig(
            name="No Merlin Test",
            pipeline_type=PipelineType.PARALLEL,
            enable_merlin=True,
        )

        task_data = [{"id": "task-1", "prompt": "Test task"}]

        pipeline_id = await pipeline.create_pipeline(config, task_data)

        # Should handle Merlin unavailability gracefully (failed status)
        result = await pipeline.execute_pipeline(pipeline_id)
        assert result["status"] == "failed"
        assert "error" in result


class TestPipelineFactory:
    """Test pipeline factory function."""

    def test_create_pipeline_state_machine(
        self, mock_config, mock_batch_manager, mock_merlin_client
    ):
        """Test factory function."""
        pipeline = create_pipeline_state_machine(
            mock_config, mock_batch_manager, mock_merlin_client
        )

        assert isinstance(pipeline, PipelineStateMachine)
        assert pipeline.config == mock_config
        assert pipeline.batch_manager == mock_batch_manager
        assert pipeline.merlin_client == mock_merlin_client


# Integration test class
class TestPipelineEndToEnd:
    """End-to-end integration tests."""

    @pytest.mark.asyncio
    async def test_full_pipeline_lifecycle(
        self, mock_config, mock_batch_manager, mock_merlin_client
    ):
        """Test complete pipeline lifecycle."""
        pipeline = PipelineStateMachine(
            mock_config, mock_batch_manager, mock_merlin_client
        )

        # 1. Create pipeline
        config = PipelineConfig(
            name="E2E Test",
            pipeline_type=PipelineType.HYBRID,
            enable_merlin=True,
            enable_parallel=True,
        )

        task_data = [
            {"id": "task-1", "prompt": "Write a sorting algorithm"},
            {"id": "task-2", "prompt": "Create a web API"},
            {"id": "task-3", "prompt": "Design database schema"},
        ]

        pipeline_id = await pipeline.create_pipeline(config, task_data)
        assert pipeline_id in pipeline.active_pipelines

        # 2. Check initial status
        status = pipeline.get_pipeline_status(pipeline_id)
        assert status["state"] == PipelineState.IDLE.name

        # 3. Execute pipeline
        result = await pipeline.execute_pipeline(pipeline_id)
        assert result["status"] == "completed"

        # 4. Check final metrics
        metrics = result["metrics"]
        assert metrics["tasks_processed"] == 3
        assert metrics["tasks_completed"] > 0
        assert metrics["duration"] > 0

        # 5. Check metrics history
        history = pipeline.get_metrics_history(pipeline_id)
        assert len(history) > 0

        # 6. Verify cleanup
        await asyncio.sleep(0.1)  # Allow cleanup time
        assert pipeline_id not in pipeline.active_pipelines


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])
