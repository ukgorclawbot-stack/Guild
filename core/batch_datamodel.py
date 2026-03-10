"""
Canonical Batch Domain Models

Consolidates batch-related dataclasses from:
- core/batch_result_parser.py (BatchResult, IndividualResult, ResultStatus)
- core/optimization/batch_processor.py (BatchResult, BatchOperation, BatchConfiguration, etc.)
- core/predictive_batch_intelligence.py (BatchPrediction, TaskComplexityProfile, etc.)
- core/predictive_batch_optimizer.py (BatchPrediction, BatchOutcome, SystemLoad, etc.)

This module provides authoritative definitions for all batch domain entities,
preventing drift and enabling cleaner cross-layer APIs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import time


# ============================================================================
# Status/State enums
# ============================================================================


class ResultStatus(Enum):
    """Result status for individual items or aggregates."""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    PENDING = "pending"


class BatchState(Enum):
    """Batch processing states."""

    COLLECTING = "collecting"
    READY = "ready"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OperationType(Enum):
    """Types of operations that can be batched."""

    DATABASE_QUERY = "database_query"
    API_REQUEST = "api_request"
    FILE_OPERATION = "file_operation"
    COMPUTATION = "computation"
    NETWORK_REQUEST = "network_request"
    CACHE_OPERATION = "cache_operation"
    CUSTOM = "custom"


class BatchPriority(Enum):
    """Batch priority levels for intelligent scheduling."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class BatchStrategy(Enum):
    """Different batch processing strategies."""

    COST_OPTIMIZED = "cost_optimized"
    SPEED_OPTIMIZED = "speed_optimized"
    BALANCED = "balanced"
    ADAPTIVE = "adaptive"


class TaskComplexity(Enum):
    """Task complexity levels for batch optimization."""

    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"
    CRITICAL = "critical"


class BatchOptimizationStrategy(Enum):
    """Optimization strategies from predictive intelligence."""

    COST_OPTIMIZED = "cost_optimized"
    SPEED_OPTIMIZED = "speed_optimized"
    BALANCED = "balanced"
    QUALITY_OPTIMIZED = "quality_optimized"


# ============================================================================
# Result models
# ============================================================================


@dataclass
class IndividualResult:
    """Result of a single batch operation (from batch_result_parser.py)."""

    item_id: str
    status: ResultStatus
    data: Optional[Dict] = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    metadata: Dict = field(default_factory=dict)


@dataclass
class BatchResult:
    """
    Aggregated result of batch operation.

    Unified definition combining semantics from:
    - batch_result_parser.py: aggregation, success rate, status determination
    - batch_processor.py: operation-level success tracking
    """

    batch_id: str
    total_items: int
    successful_items: int
    failed_items: int
    results: List[IndividualResult] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    total_duration_ms: float = 0.0
    metadata: Dict = field(default_factory=dict)

    # batch_processor.py compat fields
    operation_id: Optional[str] = None
    success: Optional[bool] = None
    result: Any = None
    error: Optional[Exception] = None
    execution_time_ms: Optional[float] = None
    batch_state: BatchState = BatchState.COMPLETED

    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.total_items == 0:
            return 0.0
        return (self.successful_items / self.total_items) * 100

    @property
    def status(self) -> ResultStatus:
        """Determine overall batch status."""
        if self.failed_items == 0:
            return ResultStatus.SUCCESS
        elif self.successful_items == 0:
            return ResultStatus.FAILED
        else:
            return ResultStatus.PARTIAL


# ============================================================================
# Operation models
# ============================================================================


@dataclass
class BatchOperation:
    """Individual operation within a batch (from batch_processor.py)."""

    operation_id: str
    operation_type: OperationType
    func: Callable
    args: Tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    priority: int = 1
    timeout_s: float = 30.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    submitted_at: float = field(default_factory=time.time)
    similarity_hash: Optional[str] = None


# ============================================================================
# Configuration models
# ============================================================================


@dataclass
class BatchConfiguration:
    """Configuration for batch processing (from batch_processor.py)."""

    operation_type: OperationType
    max_batch_size: int = 50
    min_batch_size: int = 1
    batch_timeout_s: float = 5.0
    operation_timeout_s: float = 30.0
    similarity_threshold: float = 0.8
    enable_similarity_batching: bool = True
    max_concurrent_batches: int = 5
    retry_failed_operations: bool = True
    max_retries: int = 3


# ============================================================================
# Runtime execution models
# ============================================================================


@dataclass
class BatchExecution:
    """Runtime execution context for a batch (from batch_processor.py)."""

    batch_id: str
    operation_type: OperationType
    operations: List[BatchOperation] = field(default_factory=list)
    state: BatchState = BatchState.COLLECTING
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    results: Dict[str, BatchResult] = field(default_factory=dict)
    execution_task: Optional[Any] = None  # asyncio.Task, but avoid import
    config: Optional[BatchConfiguration] = None


# ============================================================================
# Task complexity and prediction models
# ============================================================================


@dataclass
class TaskComplexityProfile:
    """Profile of task complexity for batch optimization (from predictive_batch_intelligence.py)."""

    task_id: str
    estimated_tokens: int
    complexity_score: float  # 0.0-1.0
    priority: BatchPriority
    dependencies: List[str] = field(default_factory=list)
    estimated_duration: Optional[timedelta] = None
    required_model: str = "gpt-4"
    context_requirements: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BatchPerformanceMetrics:
    """Historical performance metrics for a batch (from predictive_batch_intelligence.py)."""

    batch_id: str
    submitted_at: datetime
    completed_at: Optional[datetime]
    task_count: int
    total_tokens: int
    cost_estimate: float
    success_rate: float
    avg_quality_score: float
    processing_time: Optional[timedelta]
    optimization_strategy: BatchOptimizationStrategy
    system_load_at_submission: float


@dataclass
class BatchPrediction:
    """
    Prediction for optimal batch configuration.

    Unified definition combining semantics from:
    - predictive_batch_intelligence.py: recommended_batch_size, confidence, resource_requirements
    - predictive_batch_optimizer.py: optimal_batch_size, estimated_processing_time, recommended_timing
    """

    recommended_batch_size: int
    estimated_cost: float
    estimated_duration: timedelta
    optimal_submission_time: datetime
    confidence: float  # 0.0-1.0
    reasoning: List[str]
    optimization_strategy: BatchOptimizationStrategy
    resource_requirements: Dict[str, Any]

    # Compatibility fields from predictive_batch_optimizer.py
    optimal_batch_size: Optional[int] = None
    estimated_processing_time: Optional[timedelta] = None
    strategy_used: Optional[BatchStrategy] = None
    recommended_timing: Optional[datetime] = None


@dataclass
class BatchOutcome:
    """Actual outcome of a batch for learning purposes (from predictive_batch_optimizer.py)."""

    batch_id: str
    predicted_size: int
    actual_size: int
    predicted_time: timedelta
    actual_time: timedelta
    predicted_cost: float
    actual_cost: float
    success_rate: float
    strategy_used: BatchStrategy
    task_complexities: List[TaskComplexity]
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class SystemLoad:
    """Current system load metrics (from predictive_batch_optimizer.py)."""

    cpu_usage: float
    memory_usage: float
    active_batches: int
    queue_length: int
    api_rate_limit_remaining: int
    estimated_wait_time: timedelta
    timestamp: datetime = field(default_factory=datetime.now)
