"""
Batch Processing Engine for AAS Optimization.

This module provides intelligent batch processing with operation similarity detection,
configurable batch sizes and timeouts, and result distribution with failure isolation.
"""

import asyncio
import hashlib
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock, RLock
from typing import Any, Dict, List, Optional, Set, Callable, Union, Tuple
import json
import weakref

logger = logging.getLogger(__name__)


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


@dataclass
class BatchOperation:
    """Individual operation within a batch."""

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


@dataclass
class BatchResult:
    """Result of a batch operation."""

    operation_id: str
    success: bool
    result: Any = None
    error: Optional[Exception] = None
    execution_time_ms: float = 0.0
    batch_id: Optional[str] = None


@dataclass
class BatchConfiguration:
    """Configuration for batch processing."""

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


@dataclass
class BatchExecution:
    """Runtime execution context for a batch."""

    batch_id: str
    operation_type: OperationType
    operations: List[BatchOperation] = field(default_factory=list)
    state: BatchState = BatchState.COLLECTING
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    results: Dict[str, BatchResult] = field(default_factory=dict)
    execution_task: Optional[asyncio.Task] = None
    config: Optional[BatchConfiguration] = None


class SimilarityDetector:
    """Detects similar operations for intelligent batching."""

    def __init__(self):
        self._lock = Lock()

    def calculate_similarity_hash(self, operation: BatchOperation) -> str:
        """Calculate a hash representing operation similarity."""
        # Create a signature based on function, args structure, and operation type
        signature_parts = [
            operation.operation_type.value,
            (
                operation.func.__name__
                if hasattr(operation.func, "__name__")
                else str(operation.func)
            ),
            self._serialize_args_structure(operation.args),
            self._serialize_kwargs_structure(operation.kwargs),
        ]

        signature = "|".join(signature_parts)
        return hashlib.md5(signature.encode()).hexdigest()[:16]

    def _serialize_args_structure(self, args: Tuple) -> str:
        """Serialize the structure of arguments (not values)."""
        structure = []
        for arg in args:
            if isinstance(arg, (str, int, float, bool)):
                structure.append(type(arg).__name__)
            elif isinstance(arg, (list, tuple)):
                structure.append(f"{type(arg).__name__}[{len(arg)}]")
            elif isinstance(arg, dict):
                structure.append(f"dict[{len(arg)}]")
            else:
                structure.append(type(arg).__name__)
        return ",".join(structure)

    def _serialize_kwargs_structure(self, kwargs: Dict[str, Any]) -> str:
        """Serialize the structure of keyword arguments."""
        if not kwargs:
            return ""

        keys = sorted(kwargs.keys())
        structure_parts = []

        for key in keys:
            value = kwargs[key]
            if isinstance(value, (str, int, float, bool)):
                structure_parts.append(f"{key}:{type(value).__name__}")
            elif isinstance(value, (list, tuple)):
                structure_parts.append(f"{key}:{type(value).__name__}[{len(value)}]")
            elif isinstance(value, dict):
                structure_parts.append(f"{key}:dict[{len(value)}]")
            else:
                structure_parts.append(f"{key}:{type(value).__name__}")

        return ",".join(structure_parts)

    def are_operations_similar(
        self, op1: BatchOperation, op2: BatchOperation, threshold: float = 0.8
    ) -> bool:
        """Determine if two operations are similar enough to batch together."""
        # Must be same operation type
        if op1.operation_type != op2.operation_type:
            return False

        # Must be same function
        if op1.func != op2.func:
            return False

        # Check similarity hash
        if op1.similarity_hash and op2.similarity_hash:
            return op1.similarity_hash == op2.similarity_hash

        # Fallback to detailed comparison
        return self._detailed_similarity_check(op1, op2, threshold)

    def _detailed_similarity_check(
        self, op1: BatchOperation, op2: BatchOperation, threshold: float
    ) -> bool:
        """Perform detailed similarity check between operations."""
        similarity_score = 0.0
        total_weight = 0.0

        # Function similarity (weight: 0.4)
        if op1.func == op2.func:
            similarity_score += 0.4
        total_weight += 0.4

        # Args structure similarity (weight: 0.3)
        args1_structure = self._serialize_args_structure(op1.args)
        args2_structure = self._serialize_args_structure(op2.args)
        if args1_structure == args2_structure:
            similarity_score += 0.3
        total_weight += 0.3

        # Kwargs structure similarity (weight: 0.3)
        kwargs1_structure = self._serialize_kwargs_structure(op1.kwargs)
        kwargs2_structure = self._serialize_kwargs_structure(op2.kwargs)
        if kwargs1_structure == kwargs2_structure:
            similarity_score += 0.3
        total_weight += 0.3

        final_score = similarity_score / total_weight if total_weight > 0 else 0.0
        return final_score >= threshold


class BatchScheduler:
    """Schedules and manages batch execution timing."""

    def __init__(self):
        self._scheduled_batches: Dict[str, asyncio.Task] = {}
        self._lock = Lock()

    def schedule_batch_timeout(
        self, batch_id: str, timeout_s: float, callback: Callable
    ) -> None:
        """Schedule a batch to be processed after a timeout."""

        async def timeout_handler():
            await asyncio.sleep(timeout_s)
            try:
                await callback(batch_id)
            except Exception as e:
                logger.error(f"Batch timeout callback error for {batch_id}: {e}")

        with self._lock:
            # Cancel existing timeout if any
            if batch_id in self._scheduled_batches:
                self._scheduled_batches[batch_id].cancel()

            # Schedule new timeout
            task = asyncio.create_task(timeout_handler())
            self._scheduled_batches[batch_id] = task

    def cancel_batch_timeout(self, batch_id: str) -> None:
        """Cancel a scheduled batch timeout."""
        with self._lock:
            task = self._scheduled_batches.pop(batch_id, None)
            if task and not task.done():
                task.cancel()

    def cleanup_completed_batches(self) -> None:
        """Clean up completed batch timeout tasks."""
        with self._lock:
            completed_batches = [
                batch_id
                for batch_id, task in self._scheduled_batches.items()
                if task.done()
            ]

            for batch_id in completed_batches:
                del self._scheduled_batches[batch_id]


class ResultDistributor:
    """Distributes batch results back to individual operation callers."""

    def __init__(self):
        self._result_futures: Dict[str, asyncio.Future] = {}
        self._lock = Lock()

    def register_operation(self, operation_id: str) -> asyncio.Future:
        """Register an operation and return a future for its result."""
        with self._lock:
            if operation_id in self._result_futures:
                raise ValueError(f"Operation already registered: {operation_id}")

            future = asyncio.Future()
            self._result_futures[operation_id] = future
            return future

    def distribute_results(self, results: Dict[str, BatchResult]) -> None:
        """Distribute batch results to waiting operations."""
        with self._lock:
            for operation_id, result in results.items():
                future = self._result_futures.pop(operation_id, None)
                if future and not future.done():
                    if result.success:
                        future.set_result(result.result)
                    else:
                        future.set_exception(
                            result.error or Exception("Unknown batch error")
                        )

    def cancel_operation(self, operation_id: str) -> None:
        """Cancel a waiting operation."""
        with self._lock:
            future = self._result_futures.pop(operation_id, None)
            if future and not future.done():
                future.cancel()

    def cleanup_completed_operations(self) -> None:
        """Clean up completed operation futures."""
        with self._lock:
            completed_ops = [
                op_id for op_id, future in self._result_futures.items() if future.done()
            ]

            for op_id in completed_ops:
                del self._result_futures[op_id]


class BatchProcessingEngine:
    """
    Main engine for intelligent batch processing with similarity detection,
    configurable batching parameters, and failure isolation.
    """

    def __init__(self):
        # Core components
        self.similarity_detector = SimilarityDetector()
        self.batch_scheduler = BatchScheduler()
        self.result_distributor = ResultDistributor()

        # Batch management
        self.batches: Dict[str, BatchExecution] = {}
        self.configurations: Dict[OperationType, BatchConfiguration] = {}
        self.operation_queues: Dict[str, deque] = defaultdict(
            deque
        )  # similarity_hash -> operations
        self._lock = RLock()

        # Execution control
        self._processing_semaphores: Dict[OperationType, asyncio.Semaphore] = {}

        # Statistics
        self.stats = {
            "operations_submitted": 0,
            "operations_completed": 0,
            "operations_failed": 0,
            "batches_created": 0,
            "batches_processed": 0,
            "total_batch_time_ms": 0.0,
            "average_batch_size": 0.0,
            "similarity_matches": 0,
        }

        # Default configurations
        self._setup_default_configurations()

    def _setup_default_configurations(self) -> None:
        """Set up default configurations for different operation types."""
        default_configs = {
            OperationType.DATABASE_QUERY: BatchConfiguration(
                operation_type=OperationType.DATABASE_QUERY,
                max_batch_size=100,
                batch_timeout_s=2.0,
                similarity_threshold=0.9,
            ),
            OperationType.API_REQUEST: BatchConfiguration(
                operation_type=OperationType.API_REQUEST,
                max_batch_size=20,
                batch_timeout_s=1.0,
                similarity_threshold=0.8,
            ),
            OperationType.FILE_OPERATION: BatchConfiguration(
                operation_type=OperationType.FILE_OPERATION,
                max_batch_size=50,
                batch_timeout_s=3.0,
                similarity_threshold=0.7,
            ),
            OperationType.COMPUTATION: BatchConfiguration(
                operation_type=OperationType.COMPUTATION,
                max_batch_size=10,
                batch_timeout_s=0.5,
                similarity_threshold=0.9,
            ),
            OperationType.NETWORK_REQUEST: BatchConfiguration(
                operation_type=OperationType.NETWORK_REQUEST,
                max_batch_size=30,
                batch_timeout_s=1.5,
                similarity_threshold=0.8,
            ),
            OperationType.CACHE_OPERATION: BatchConfiguration(
                operation_type=OperationType.CACHE_OPERATION,
                max_batch_size=200,
                batch_timeout_s=0.1,
                similarity_threshold=0.95,
            ),
        }

        for op_type, config in default_configs.items():
            self.register_configuration(config)

    def register_configuration(self, config: BatchConfiguration) -> None:
        """Register a batch configuration for an operation type."""
        with self._lock:
            self.configurations[config.operation_type] = config

            # Create semaphore for concurrent batch limit
            if config.operation_type not in self._processing_semaphores:
                self._processing_semaphores[config.operation_type] = asyncio.Semaphore(
                    config.max_concurrent_batches
                )

        logger.info(f"Registered batch configuration for {config.operation_type.value}")

    async def submit_operation(self, operation: BatchOperation) -> Any:
        """Submit an operation for batch processing."""
        # Generate similarity hash
        operation.similarity_hash = self.similarity_detector.calculate_similarity_hash(
            operation
        )

        # Register for result distribution
        result_future = self.result_distributor.register_operation(
            operation.operation_id
        )

        with self._lock:
            # Update statistics
            self.stats["operations_submitted"] += 1

            # Get configuration
            config = self.configurations.get(operation.operation_type)
            if not config:
                raise ValueError(
                    f"No configuration for operation type: {operation.operation_type}"
                )

            # Find or create appropriate batch
            batch_id = self._find_or_create_batch(operation, config)

            # Add operation to batch
            batch = self.batches[batch_id]
            batch.operations.append(operation)

            logger.debug(
                f"Added operation {operation.operation_id} to batch {batch_id}"
            )

            # Check if batch is ready for processing
            if len(batch.operations) >= config.max_batch_size:
                await self._process_batch_immediately(batch_id)
            elif len(batch.operations) == 1:
                # Schedule timeout for first operation in batch
                self.batch_scheduler.schedule_batch_timeout(
                    batch_id, config.batch_timeout_s, self._process_batch_by_timeout
                )

        # Wait for result
        try:
            return await result_future
        except asyncio.CancelledError:
            self.result_distributor.cancel_operation(operation.operation_id)
            raise

    def _find_or_create_batch(
        self, operation: BatchOperation, config: BatchConfiguration
    ) -> str:
        """Find an existing batch or create a new one for the operation."""
        # Look for existing batch with similar operations
        if config.enable_similarity_batching:
            for batch_id, batch in self.batches.items():
                if (
                    batch.operation_type == operation.operation_type
                    and batch.state == BatchState.COLLECTING
                    and len(batch.operations) < config.max_batch_size
                ):

                    # Check if operations are similar
                    if batch.operations:
                        first_op = batch.operations[0]
                        if self.similarity_detector.are_operations_similar(
                            operation, first_op, config.similarity_threshold
                        ):
                            self.stats["similarity_matches"] += 1
                            return batch_id

        # Create new batch
        batch_id = f"batch_{operation.operation_type.value}_{int(time.time() * 1000)}_{len(self.batches)}"

        batch = BatchExecution(
            batch_id=batch_id, operation_type=operation.operation_type, config=config
        )

        self.batches[batch_id] = batch
        self.stats["batches_created"] += 1

        logger.debug(f"Created new batch: {batch_id}")
        return batch_id

    async def _process_batch_immediately(self, batch_id: str) -> None:
        """Process a batch immediately (when it reaches max size)."""
        # Cancel any scheduled timeout
        self.batch_scheduler.cancel_batch_timeout(batch_id)

        # Process the batch
        await self._process_batch(batch_id)

    async def _process_batch_by_timeout(self, batch_id: str) -> None:
        """Process a batch due to timeout."""
        with self._lock:
            batch = self.batches.get(batch_id)
            if not batch or batch.state != BatchState.COLLECTING:
                return

            # Only process if we have operations and meet minimum batch size
            config = batch.config
            if len(batch.operations) >= config.min_batch_size:
                await self._process_batch(batch_id)

    async def _process_batch(self, batch_id: str) -> None:
        """Process a batch of operations."""
        with self._lock:
            batch = self.batches.get(batch_id)
            if not batch or batch.state != BatchState.COLLECTING:
                return

            if not batch.operations:
                return

            batch.state = BatchState.READY
            config = batch.config

        # Acquire semaphore for concurrent batch processing
        semaphore = self._processing_semaphores.get(batch.operation_type)
        if not semaphore:
            logger.error(f"No semaphore for operation type: {batch.operation_type}")
            return

        async with semaphore:
            try:
                with self._lock:
                    batch.state = BatchState.PROCESSING
                    batch.started_at = time.time()

                logger.info(
                    f"Processing batch {batch_id} with {len(batch.operations)} operations"
                )

                # Execute batch operations
                start_time = time.time()
                results = await self._execute_batch_operations(batch)
                execution_time = (time.time() - start_time) * 1000

                # Update batch state and results
                with self._lock:
                    batch.state = BatchState.COMPLETED
                    batch.completed_at = time.time()
                    batch.results = results

                    # Update statistics
                    self.stats["batches_processed"] += 1
                    self.stats["total_batch_time_ms"] += execution_time
                    self.stats["operations_completed"] += len(
                        [r for r in results.values() if r.success]
                    )
                    self.stats["operations_failed"] += len(
                        [r for r in results.values() if not r.success]
                    )

                    # Update average batch size
                    total_ops = (
                        self.stats["operations_completed"]
                        + self.stats["operations_failed"]
                    )
                    if self.stats["batches_processed"] > 0:
                        self.stats["average_batch_size"] = (
                            total_ops / self.stats["batches_processed"]
                        )

                # Distribute results
                self.result_distributor.distribute_results(results)

                logger.info(f"Completed batch {batch_id} in {execution_time:.2f}ms")

            except Exception as e:
                logger.error(f"Batch processing error for {batch_id}: {e}")

                with self._lock:
                    batch.state = BatchState.FAILED
                    batch.completed_at = time.time()

                # Create error results for all operations
                error_results = {}
                for operation in batch.operations:
                    error_results[operation.operation_id] = BatchResult(
                        operation_id=operation.operation_id,
                        success=False,
                        error=e,
                        batch_id=batch_id,
                    )

                self.result_distributor.distribute_results(error_results)

    async def _execute_batch_operations(
        self, batch: BatchExecution
    ) -> Dict[str, BatchResult]:
        """Execute all operations in a batch."""
        results = {}

        # Check if the function supports batch execution
        if batch.operations and hasattr(batch.operations[0].func, "__batch_execute__"):
            # Use batch-aware function
            results = await self._execute_batch_aware_operations(batch)
        else:
            # Execute operations individually but concurrently
            results = await self._execute_individual_operations(batch)

        return results

    async def _execute_batch_aware_operations(
        self, batch: BatchExecution
    ) -> Dict[str, BatchResult]:
        """Execute operations using a batch-aware function."""
        results = {}

        try:
            # Prepare batch arguments
            batch_args = []
            batch_kwargs = []
            operation_ids = []

            for operation in batch.operations:
                batch_args.append(operation.args)
                batch_kwargs.append(operation.kwargs)
                operation_ids.append(operation.operation_id)

            # Execute batch function
            start_time = time.time()
            batch_results = await batch.operations[0].func.__batch_execute__(
                batch_args, batch_kwargs
            )
            execution_time = (time.time() - start_time) * 1000

            # Process results
            for i, operation_id in enumerate(operation_ids):
                if i < len(batch_results):
                    result_data = batch_results[i]
                    if isinstance(result_data, Exception):
                        results[operation_id] = BatchResult(
                            operation_id=operation_id,
                            success=False,
                            error=result_data,
                            execution_time_ms=execution_time / len(operation_ids),
                            batch_id=batch.batch_id,
                        )
                    else:
                        results[operation_id] = BatchResult(
                            operation_id=operation_id,
                            success=True,
                            result=result_data,
                            execution_time_ms=execution_time / len(operation_ids),
                            batch_id=batch.batch_id,
                        )
                else:
                    results[operation_id] = BatchResult(
                        operation_id=operation_id,
                        success=False,
                        error=Exception("No result returned for operation"),
                        batch_id=batch.batch_id,
                    )

        except Exception as e:
            # If batch execution fails, mark all operations as failed
            for operation in batch.operations:
                results[operation.operation_id] = BatchResult(
                    operation_id=operation.operation_id,
                    success=False,
                    error=e,
                    batch_id=batch.batch_id,
                )

        return results

    async def _execute_individual_operations(
        self, batch: BatchExecution
    ) -> Dict[str, BatchResult]:
        """Execute operations individually but concurrently."""
        results = {}

        async def execute_single_operation(
            operation: BatchOperation,
        ) -> Tuple[str, BatchResult]:
            try:
                start_time = time.time()

                if asyncio.iscoroutinefunction(operation.func):
                    result = await asyncio.wait_for(
                        operation.func(*operation.args, **operation.kwargs),
                        timeout=operation.timeout_s,
                    )
                else:
                    # Run sync function in thread pool
                    loop = asyncio.get_event_loop()
                    result = await asyncio.wait_for(
                        loop.run_in_executor(
                            None,
                            lambda: operation.func(*operation.args, **operation.kwargs),
                        ),
                        timeout=operation.timeout_s,
                    )

                execution_time = (time.time() - start_time) * 1000

                return operation.operation_id, BatchResult(
                    operation_id=operation.operation_id,
                    success=True,
                    result=result,
                    execution_time_ms=execution_time,
                    batch_id=batch.batch_id,
                )

            except Exception as e:
                execution_time = (
                    (time.time() - start_time) * 1000
                    if "start_time" in locals()
                    else 0.0
                )

                return operation.operation_id, BatchResult(
                    operation_id=operation.operation_id,
                    success=False,
                    error=e,
                    execution_time_ms=execution_time,
                    batch_id=batch.batch_id,
                )

        # Execute all operations concurrently
        tasks = [execute_single_operation(op) for op in batch.operations]

        try:
            completed_results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in completed_results:
                if isinstance(result, Exception):
                    logger.error(f"Unexpected error in batch operation: {result}")
                else:
                    operation_id, batch_result = result
                    results[operation_id] = batch_result

        except Exception as e:
            logger.error(f"Error executing batch operations: {e}")

            # Create error results for all operations
            for operation in batch.operations:
                results[operation.operation_id] = BatchResult(
                    operation_id=operation.operation_id,
                    success=False,
                    error=e,
                    batch_id=batch.batch_id,
                )

        return results

    def get_batch_status(self, batch_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed status of a batch."""
        with self._lock:
            batch = self.batches.get(batch_id)
            if not batch:
                return None

            return {
                "batch_id": batch_id,
                "operation_type": batch.operation_type.value,
                "state": batch.state.value,
                "operation_count": len(batch.operations),
                "created_at": batch.created_at,
                "started_at": batch.started_at,
                "completed_at": batch.completed_at,
                "results_count": len(batch.results),
                "successful_operations": len(
                    [r for r in batch.results.values() if r.success]
                ),
                "failed_operations": len(
                    [r for r in batch.results.values() if not r.success]
                ),
            }

    def get_engine_status(self) -> Dict[str, Any]:
        """Get comprehensive engine status."""
        with self._lock:
            # Count batches by state
            state_counts = defaultdict(int)
            for batch in self.batches.values():
                state_counts[batch.state.value] += 1

            # Count operations by type
            type_counts = defaultdict(int)
            for batch in self.batches.values():
                type_counts[batch.operation_type.value] += len(batch.operations)

            return {
                "statistics": self.stats.copy(),
                "batch_counts_by_state": dict(state_counts),
                "operation_counts_by_type": dict(type_counts),
                "total_batches": len(self.batches),
                "configurations": {
                    op_type.value: {
                        "max_batch_size": config.max_batch_size,
                        "batch_timeout_s": config.batch_timeout_s,
                        "similarity_threshold": config.similarity_threshold,
                    }
                    for op_type, config in self.configurations.items()
                },
            }

    def cleanup_completed_batches(self, max_age_hours: int = 24) -> int:
        """Clean up old completed batches."""
        cutoff_time = time.time() - (max_age_hours * 3600)
        cleaned_count = 0

        with self._lock:
            batch_ids_to_remove = []

            for batch_id, batch in self.batches.items():
                if (
                    batch.state
                    in [BatchState.COMPLETED, BatchState.FAILED, BatchState.CANCELLED]
                    and batch.completed_at
                    and batch.completed_at < cutoff_time
                ):
                    batch_ids_to_remove.append(batch_id)

            for batch_id in batch_ids_to_remove:
                del self.batches[batch_id]
                cleaned_count += 1

        # Clean up scheduler and distributor
        self.batch_scheduler.cleanup_completed_batches()
        self.result_distributor.cleanup_completed_operations()

        if cleaned_count > 0:
            logger.info(f"Cleaned up {cleaned_count} old batches")

        return cleaned_count

    async def shutdown(self, timeout: float = 30.0) -> None:
        """Gracefully shutdown the batch processing engine."""
        logger.info("Shutting down batch processing engine...")

        # Cancel all scheduled timeouts
        with self._lock:
            batch_ids = list(self.batches.keys())

        for batch_id in batch_ids:
            self.batch_scheduler.cancel_batch_timeout(batch_id)

        # Wait for running batches to complete
        running_batches = []
        with self._lock:
            for batch in self.batches.values():
                if batch.execution_task and not batch.execution_task.done():
                    running_batches.append(batch.execution_task)

        if running_batches:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*running_batches, return_exceptions=True),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                logger.warning("Some batches did not complete during shutdown")

                # Cancel remaining tasks
                for task in running_batches:
                    if not task.done():
                        task.cancel()

        logger.info("Batch processing engine shutdown complete")


# Global batch processing engine instance
batch_processor = BatchProcessingEngine()
