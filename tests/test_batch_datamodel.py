"""Test suite for consolidated batch datamodel."""

import pytest
from datetime import datetime, timedelta

from core.batch_datamodel import (
    ResultStatus,
    BatchState,
    OperationType,
    BatchPriority,
    BatchStrategy,
    TaskComplexity,
    BatchOptimizationStrategy,
    IndividualResult,
    BatchResult,
    BatchOperation,
    BatchConfiguration,
    BatchExecution,
    TaskComplexityProfile,
    BatchPerformanceMetrics,
    BatchPrediction,
    BatchOutcome,
    SystemLoad,
)


def test_result_status_enum():
    """ResultStatus enum has required values."""
    assert ResultStatus.SUCCESS.value == "success"
    assert ResultStatus.PARTIAL.value == "partial"
    assert ResultStatus.FAILED.value == "failed"
    assert ResultStatus.PENDING.value == "pending"


def test_batch_state_enum():
    """BatchState enum has required values."""
    assert BatchState.COLLECTING.value == "collecting"
    assert BatchState.PROCESSING.value == "processing"
    assert BatchState.COMPLETED.value == "completed"


def test_individual_result():
    """IndividualResult can be created and accessed."""
    result = IndividualResult(
        item_id="item1",
        status=ResultStatus.SUCCESS,
        data={"key": "value"},
        duration_ms=100.0,
    )
    assert result.item_id == "item1"
    assert result.status == ResultStatus.SUCCESS
    assert result.data == {"key": "value"}


def test_batch_result_success_rate():
    """BatchResult calculates success rate correctly."""
    result = BatchResult(
        batch_id="batch1",
        total_items=10,
        successful_items=8,
        failed_items=2,
    )
    assert result.success_rate == 80.0


def test_batch_result_status_property():
    """BatchResult status property determines overall status."""
    # All successful
    result1 = BatchResult(batch_id="b1", total_items=5, successful_items=5, failed_items=0)
    assert result1.status == ResultStatus.SUCCESS

    # All failed
    result2 = BatchResult(batch_id="b2", total_items=5, successful_items=0, failed_items=5)
    assert result2.status == ResultStatus.FAILED

    # Partial
    result3 = BatchResult(batch_id="b3", total_items=5, successful_items=3, failed_items=2)
    assert result3.status == ResultStatus.PARTIAL


def test_batch_operation():
    """BatchOperation can be created with function reference."""
    def dummy_func():
        return "result"

    op = BatchOperation(
        operation_id="op1",
        operation_type=OperationType.COMPUTATION,
        func=dummy_func,
        args=(1, 2),
        kwargs={"key": "value"},
    )
    assert op.operation_id == "op1"
    assert op.func == dummy_func
    assert op.args == (1, 2)
    assert op.kwargs == {"key": "value"}


def test_batch_configuration():
    """BatchConfiguration can be created with defaults."""
    config = BatchConfiguration(operation_type=OperationType.API_REQUEST)
    assert config.max_batch_size == 50
    assert config.batch_timeout_s == 5.0
    assert config.enable_similarity_batching is True


def test_batch_execution():
    """BatchExecution tracks batch state and results."""
    exec_ctx = BatchExecution(
        batch_id="exec1",
        operation_type=OperationType.DATABASE_QUERY,
        state=BatchState.PROCESSING,
    )
    assert exec_ctx.batch_id == "exec1"
    assert exec_ctx.state == BatchState.PROCESSING
    assert exec_ctx.results == {}


def test_task_complexity_profile():
    """TaskComplexityProfile captures task characteristics."""
    profile = TaskComplexityProfile(
        task_id="task1",
        estimated_tokens=1000,
        complexity_score=0.7,
        priority=BatchPriority.HIGH,
        required_model="gpt-4",
    )
    assert profile.task_id == "task1"
    assert profile.complexity_score == 0.7
    assert profile.priority == BatchPriority.HIGH


def test_batch_prediction_unified():
    """BatchPrediction works with unified fields."""
    pred = BatchPrediction(
        recommended_batch_size=20,
        estimated_cost=10.5,
        estimated_duration=timedelta(seconds=30),
        optimal_submission_time=datetime.now(),
        confidence=0.95,
        reasoning=["reason1", "reason2"],
        optimization_strategy=BatchOptimizationStrategy.COST_OPTIMIZED,
        resource_requirements={"cpu": "2", "memory": "4GB"},
    )
    assert pred.recommended_batch_size == 20
    assert pred.confidence == 0.95
    assert len(pred.reasoning) == 2


def test_batch_outcome():
    """BatchOutcome tracks prediction accuracy."""
    outcome = BatchOutcome(
        batch_id="batch1",
        predicted_size=20,
        actual_size=18,
        predicted_time=timedelta(seconds=30),
        actual_time=timedelta(seconds=28),
        predicted_cost=10.5,
        actual_cost=9.8,
        success_rate=0.95,
        strategy_used=BatchStrategy.BALANCED,
        task_complexities=[TaskComplexity.MODERATE],
    )
    assert outcome.batch_id == "batch1"
    assert outcome.success_rate == 0.95
    assert outcome.strategy_used == BatchStrategy.BALANCED


def test_system_load():
    """SystemLoad captures system metrics."""
    load = SystemLoad(
        cpu_usage=45.5,
        memory_usage=60.0,
        active_batches=5,
        queue_length=10,
        api_rate_limit_remaining=100,
        estimated_wait_time=timedelta(seconds=5),
    )
    assert load.cpu_usage == 45.5
    assert load.active_batches == 5


def test_batch_priority_enum():
    """BatchPriority enum has all levels."""
    assert BatchPriority.LOW.value == "low"
    assert BatchPriority.MEDIUM.value == "medium"
    assert BatchPriority.HIGH.value == "high"
    assert BatchPriority.URGENT.value == "urgent"


def test_batch_strategy_enum():
    """BatchStrategy enum supports different strategies."""
    assert BatchStrategy.COST_OPTIMIZED.value == "cost_optimized"
    assert BatchStrategy.SPEED_OPTIMIZED.value == "speed_optimized"
    assert BatchStrategy.BALANCED.value == "balanced"
    assert BatchStrategy.ADAPTIVE.value == "adaptive"


def test_operation_type_enum():
    """OperationType enum covers common batch operations."""
    assert OperationType.DATABASE_QUERY.value == "database_query"
    assert OperationType.API_REQUEST.value == "api_request"
    assert OperationType.FILE_OPERATION.value == "file_operation"
    assert OperationType.COMPUTATION.value == "computation"


def test_backward_compat_batch_result_fields():
    """BatchResult supports backward-compat fields from batch_processor.py."""
    result = BatchResult(
        batch_id="batch1",
        total_items=5,
        successful_items=5,
        failed_items=0,
        operation_id="op123",
        success=True,
        result={"data": "value"},
        execution_time_ms=150.5,
    )
    assert result.operation_id == "op123"
    assert result.success is True
    assert result.execution_time_ms == 150.5
