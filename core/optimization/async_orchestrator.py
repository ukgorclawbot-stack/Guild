"""
Async Task Orchestrator for AAS Optimization.

This module provides intelligent task orchestration with dependency analysis,
parallel execution planning, and comprehensive error handling with retry logic.
"""

import asyncio
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
from typing import Any, Dict, List, Optional, Set, Callable, Tuple
import traceback

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

logger = logging.getLogger(__name__)


class TaskState(Enum):
    """Task execution states."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"
    SKIPPED = "skipped"


class TaskPriority(Enum):
    """Task priority levels."""

    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class TaskResult:
    """Result of task execution."""

    task_id: str
    success: bool
    result: Any = None
    error: Optional[Exception] = None
    execution_time_ms: float = 0.0
    retry_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskDefinition:
    """Definition of a task to be executed."""

    task_id: str
    name: str
    func: Callable
    args: Tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    dependencies: Set[str] = field(default_factory=set)
    priority: TaskPriority = TaskPriority.NORMAL
    timeout_s: float = 300.0  # 5 minutes default
    max_retries: int = 3
    retry_delay_s: float = 1.0
    retry_backoff: float = 2.0
    tags: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskExecution:
    """Runtime execution context for a task."""

    definition: TaskDefinition
    state: TaskState = TaskState.PENDING
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    result: Optional[TaskResult] = None
    retry_count: int = 0
    execution_task: Optional[asyncio.Task] = None
    dependents: Set[str] = field(default_factory=set)
    progress: float = 0.0
    status_message: str = ""


class DependencyAnalyzer:
    """Analyzes task dependencies and creates execution plans."""

    def __init__(self):
        self._lock = Lock()

    def analyze_dependencies(self, tasks: Dict[str, TaskDefinition]) -> Dict[str, Any]:
        """Analyze task dependencies and detect issues."""
        with self._lock:
            analysis = {
                "dependency_graph": {},
                "execution_levels": [],
                "circular_dependencies": [],
                "missing_dependencies": [],
                "parallel_groups": [],
            }

            # Build dependency graph
            for task_id, task in tasks.items():
                analysis["dependency_graph"][task_id] = list(task.dependencies)

            # Detect circular dependencies
            analysis["circular_dependencies"] = self._detect_circular_dependencies(
                analysis["dependency_graph"]
            )

            # Find missing dependencies
            all_task_ids = set(tasks.keys())
            for task_id, task in tasks.items():
                missing = task.dependencies - all_task_ids
                if missing:
                    analysis["missing_dependencies"].append(
                        {"task_id": task_id, "missing": list(missing)}
                    )

            # Create execution levels (topological sort)
            if (
                not analysis["circular_dependencies"]
                and not analysis["missing_dependencies"]
            ):
                analysis["execution_levels"] = self._create_execution_levels(
                    analysis["dependency_graph"]
                )
                analysis["parallel_groups"] = self._identify_parallel_groups(
                    analysis["execution_levels"], tasks
                )

            return analysis

    def _detect_circular_dependencies(
        self, graph: Dict[str, List[str]]
    ) -> List[List[str]]:
        """Detect circular dependencies using DFS."""
        visited = set()
        rec_stack = set()
        cycles = []

        def dfs(node: str, path: List[str]) -> None:
            if node in rec_stack:
                # Found a cycle
                cycle_start = path.index(node)
                cycles.append(path[cycle_start:] + [node])
                return

            if node in visited:
                return

            visited.add(node)
            rec_stack.add(node)

            for neighbor in graph.get(node, []):
                dfs(neighbor, path + [node])

            rec_stack.remove(node)

        for node in graph:
            if node not in visited:
                dfs(node, [])

        return cycles

    def _create_execution_levels(self, graph: Dict[str, List[str]]) -> List[List[str]]:
        """Create execution levels using topological sort."""
        # Calculate in-degrees
        in_degree = defaultdict(int)
        all_nodes = set(graph.keys())

        for node in graph:
            for neighbor in graph[node]:
                in_degree[neighbor] += 1
                all_nodes.add(neighbor)

        # Initialize queue with nodes having no dependencies
        queue = deque([node for node in all_nodes if in_degree[node] == 0])
        levels = []

        while queue:
            current_level = []
            level_size = len(queue)

            for _ in range(level_size):
                node = queue.popleft()
                current_level.append(node)

                # Reduce in-degree for neighbors
                for neighbor in graph.get(node, []):
                    in_degree[neighbor] -= 1
                    if in_degree[neighbor] == 0:
                        queue.append(neighbor)

            if current_level:
                levels.append(current_level)

        return levels

    def _identify_parallel_groups(
        self, levels: List[List[str]], tasks: Dict[str, TaskDefinition]
    ) -> List[Dict[str, Any]]:
        """Identify groups of tasks that can run in parallel."""
        parallel_groups = []

        for level_idx, level in enumerate(levels):
            if len(level) > 1:
                # Group by priority and resource requirements
                priority_groups = defaultdict(list)

                for task_id in level:
                    task = tasks.get(task_id)
                    if task:
                        priority_groups[task.priority].append(task_id)

                for priority, task_ids in priority_groups.items():
                    if len(task_ids) > 1:
                        parallel_groups.append(
                            {
                                "level": level_idx,
                                "priority": priority.value,
                                "tasks": task_ids,
                                "estimated_parallelism": min(
                                    len(task_ids), 4
                                ),  # Limit concurrency
                            }
                        )

        return parallel_groups


class RetryManager(LifecycleStateMixin):
    """Manages task retry logic with exponential backoff."""

    def __init__(self):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self._retry_history: Dict[str, List[float]] = defaultdict(list)
        self._lock = Lock()
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        return (
            StatusPayloadBuilder("RetryManager")
            .with_lifecycle_state(self._lifecycle_state)
            .with_health_status(HealthStatus.HEALTHY)
            .with_metrics({"tracked_tasks": len(self._retry_history)})
            .build()
        )

    def health_check(self) -> HealthCheckResult:
        checks = {
            "lifecycle_running": self.is_running(),
            "history_dict_ok": isinstance(self._retry_history, defaultdict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="RetryManager operational",
            checks=checks,
        )

    def should_retry(self, task: TaskExecution, error: Exception) -> bool:
        """Determine if a task should be retried."""
        if task.retry_count >= task.definition.max_retries:
            return False

        # Don't retry certain types of errors
        if isinstance(error, (asyncio.CancelledError, KeyboardInterrupt)):
            return False

        # Don't retry validation errors
        if (
            isinstance(error, (ValueError, TypeError))
            and "validation" in str(error).lower()
        ):
            return False

        return True

    def calculate_retry_delay(self, task: TaskExecution) -> float:
        """Calculate delay before retry with exponential backoff."""
        base_delay = task.definition.retry_delay_s
        backoff_factor = task.definition.retry_backoff

        delay = base_delay * (backoff_factor**task.retry_count)

        # Add jitter to prevent thundering herd
        import random

        jitter = random.uniform(0.8, 1.2)

        return delay * jitter

    def record_retry(self, task_id: str) -> None:
        """Record a retry attempt."""
        with self._lock:
            self._retry_history[task_id].append(time.time())

    def get_retry_stats(self, task_id: str) -> Dict[str, Any]:
        """Get retry statistics for a task."""
        with self._lock:
            history = self._retry_history.get(task_id, [])

            if not history:
                return {"retry_count": 0, "last_retry": None, "retry_rate": 0.0}

            now = time.time()
            recent_retries = [t for t in history if now - t < 3600]  # Last hour

            return {
                "retry_count": len(history),
                "last_retry": max(history) if history else None,
                "retry_rate": len(recent_retries) / 60.0,  # Retries per minute
                "recent_retries": len(recent_retries),
            }


class ProgressTracker:
    """Tracks task execution progress and provides status updates."""

    def __init__(self):
        self._progress_callbacks: Dict[str, List[Callable]] = defaultdict(list)
        self._lock = Lock()

    def register_progress_callback(self, task_id: str, callback: Callable) -> None:
        """Register a progress callback for a task."""
        with self._lock:
            self._progress_callbacks[task_id].append(callback)

    def update_progress(self, task_id: str, progress: float, message: str = "") -> None:
        """Update task progress and notify callbacks."""
        progress = max(0.0, min(1.0, progress))  # Clamp to [0, 1]

        with self._lock:
            callbacks = self._progress_callbacks.get(task_id, [])

        # Notify callbacks
        for callback in callbacks:
            try:
                callback(task_id, progress, message)
            except Exception as e:
                logger.error(f"Progress callback error for task {task_id}: {e}")

    def cleanup_task(self, task_id: str) -> None:
        """Clean up progress tracking for a completed task."""
        with self._lock:
            self._progress_callbacks.pop(task_id, None)


class AsyncTaskOrchestrator:
    """
    Main orchestrator for asynchronous task execution with dependency management,
    parallel execution, and comprehensive error handling.
    """

    def __init__(self, max_concurrent_tasks: int = 10):
        self.max_concurrent_tasks = max_concurrent_tasks

        # Core components
        self.dependency_analyzer = DependencyAnalyzer()
        self.retry_manager = RetryManager()
        self.progress_tracker = ProgressTracker()

        # Task management
        self.tasks: Dict[str, TaskExecution] = {}
        self.execution_queue: asyncio.Queue = asyncio.Queue()
        self.running_tasks: Dict[str, asyncio.Task] = {}
        self._lock = Lock()

        # Execution control
        self._executor_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
        self._semaphore = asyncio.Semaphore(max_concurrent_tasks)

        # Statistics
        self.stats = {
            "tasks_submitted": 0,
            "tasks_completed": 0,
            "tasks_failed": 0,
            "tasks_retried": 0,
            "total_execution_time_ms": 0.0,
            "average_execution_time_ms": 0.0,
        }

        self._start_executor()

    def _start_executor(self) -> None:
        """Start the background task executor."""
        try:
            loop = asyncio.get_event_loop()
            if not loop.is_closed():
                self._executor_task = loop.create_task(self._executor_loop())
        except RuntimeError:
            # No event loop, executor will be started manually
            pass

    def _ensure_executor_running(self) -> None:
        """Ensure the executor is running."""
        if self._executor_task is None or self._executor_task.done():
            try:
                loop = asyncio.get_event_loop()
                if not loop.is_closed():
                    self._executor_task = loop.create_task(self._executor_loop())
            except RuntimeError:
                # No event loop available
                pass

    async def _executor_loop(self) -> None:
        """Main executor loop for processing tasks."""
        while not self._shutdown_event.is_set():
            try:
                # Wait for tasks or shutdown
                try:
                    task_id = await asyncio.wait_for(
                        self.execution_queue.get(), timeout=1.0
                    )
                except asyncio.TimeoutError:
                    continue

                # Execute the task concurrently (bounded by semaphore)
                asyncio.create_task(self._execute_task_async(task_id))

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Executor loop error: {e}")

    def submit_task(self, task_def: TaskDefinition) -> str:
        """Submit a task for execution."""
        # Ensure executor is running
        self._ensure_executor_running()

        with self._lock:
            if task_def.task_id in self.tasks:
                raise ValueError(f"Task already exists: {task_def.task_id}")

            # Create execution context
            execution = TaskExecution(definition=task_def)
            self.tasks[task_def.task_id] = execution

            # Update statistics
            self.stats["tasks_submitted"] += 1

            logger.info(f"Submitted task: {task_def.task_id} ({task_def.name})")

        # Check if dependencies are satisfied
        self._check_and_queue_task(task_def.task_id)

        return task_def.task_id

    def submit_batch(self, task_defs: List[TaskDefinition]) -> List[str]:
        """Submit multiple tasks as a batch."""
        task_ids = []

        # Submit all tasks first
        for task_def in task_defs:
            task_id = self.submit_task(task_def)
            task_ids.append(task_id)

        # Analyze dependencies and optimize execution order
        self._optimize_batch_execution(task_ids)

        return task_ids

    def _optimize_batch_execution(self, task_ids: List[str]) -> None:
        """Optimize execution order for a batch of tasks."""
        # Get task definitions for analysis
        tasks = {}
        with self._lock:
            for task_id in task_ids:
                if task_id in self.tasks:
                    tasks[task_id] = self.tasks[task_id].definition

        # Analyze dependencies
        analysis = self.dependency_analyzer.analyze_dependencies(tasks)

        if analysis["circular_dependencies"]:
            logger.error(
                f"Circular dependencies detected: {analysis['circular_dependencies']}"
            )
            return

        if analysis["missing_dependencies"]:
            logger.error(f"Missing dependencies: {analysis['missing_dependencies']}")
            return

        # Queue tasks in optimal order
        for level in analysis["execution_levels"]:
            for task_id in level:
                if task_id in task_ids:
                    self._check_and_queue_task(task_id)

    def _check_and_queue_task(self, task_id: str) -> None:
        """Check if task dependencies are satisfied and queue if ready."""
        with self._lock:
            execution = self.tasks.get(task_id)
            if not execution or execution.state != TaskState.PENDING:
                return

            # Check if all dependencies are completed
            dependencies_satisfied = True
            for dep_id in execution.definition.dependencies:
                dep_execution = self.tasks.get(dep_id)
                if not dep_execution or dep_execution.state != TaskState.COMPLETED:
                    dependencies_satisfied = False
                    break

            if dependencies_satisfied:
                execution.state = TaskState.QUEUED
                # Queue for execution (non-blocking)
                try:
                    self.execution_queue.put_nowait(task_id)
                    # If no executor is running, process immediately
                    if self._executor_task is None or self._executor_task.done():
                        asyncio.create_task(self._execute_task_async(task_id))
                except asyncio.QueueFull:
                    logger.warning(f"Execution queue full, task {task_id} will wait")
                except Exception as e:
                    logger.error(f"Error queuing task {task_id}: {e}")
                    # Fallback: execute directly
                    asyncio.create_task(self._execute_task_async(task_id))

    async def _execute_task_async(self, task_id: str) -> None:
        """Execute a single task asynchronously."""
        async with self._semaphore:  # Limit concurrent tasks
            with self._lock:
                execution = self.tasks.get(task_id)
                if not execution or execution.state != TaskState.QUEUED:
                    return

                execution.state = TaskState.RUNNING
                execution.started_at = time.time()
                self.running_tasks[task_id] = asyncio.current_task()

            try:
                # Update progress
                self.progress_tracker.update_progress(
                    task_id, 0.0, "Starting execution"
                )

                # Execute the task function
                start_time = time.time()

                if asyncio.iscoroutinefunction(execution.definition.func):
                    result = await asyncio.wait_for(
                        execution.definition.func(
                            *execution.definition.args, **execution.definition.kwargs
                        ),
                        timeout=execution.definition.timeout_s,
                    )
                else:
                    # Run sync function in thread pool
                    loop = asyncio.get_event_loop()
                    result = await asyncio.wait_for(
                        loop.run_in_executor(
                            None,
                            lambda: execution.definition.func(
                                *execution.definition.args,
                                **execution.definition.kwargs,
                            ),
                        ),
                        timeout=execution.definition.timeout_s,
                    )

                execution_time = (time.time() - start_time) * 1000

                # Create successful result
                task_result = TaskResult(
                    task_id=task_id,
                    success=True,
                    result=result,
                    execution_time_ms=execution_time,
                    retry_count=execution.retry_count,
                )

                # Update execution state
                with self._lock:
                    execution.state = TaskState.COMPLETED
                    execution.completed_at = time.time()
                    execution.result = task_result
                    execution.progress = 1.0
                    execution.status_message = "Completed successfully"

                    # Update statistics
                    self.stats["tasks_completed"] += 1
                    self.stats["total_execution_time_ms"] += execution_time
                    self.stats["average_execution_time_ms"] = self.stats[
                        "total_execution_time_ms"
                    ] / max(self.stats["tasks_completed"], 1)

                logger.info(f"Task completed: {task_id} in {execution_time:.2f}ms")

                # Update progress
                self.progress_tracker.update_progress(task_id, 1.0, "Completed")

                # Check and queue dependent tasks
                self._queue_dependent_tasks(task_id)

            except Exception as e:
                await self._handle_task_error(task_id, e)

            finally:
                with self._lock:
                    self.running_tasks.pop(task_id, None)

                # Cleanup progress tracking
                self.progress_tracker.cleanup_task(task_id)

    async def _handle_task_error(self, task_id: str, error: Exception) -> None:
        """Handle task execution errors with retry logic."""
        with self._lock:
            execution = self.tasks.get(task_id)
            if not execution:
                return

        logger.error(f"Task {task_id} failed: {error}")
        logger.debug(f"Task {task_id} traceback: {traceback.format_exc()}")

        # Check if we should retry
        if self.retry_manager.should_retry(execution, error):
            # Schedule retry
            execution.retry_count += 1
            execution.state = TaskState.RETRYING

            retry_delay = self.retry_manager.calculate_retry_delay(execution)
            self.retry_manager.record_retry(task_id)

            logger.info(
                f"Retrying task {task_id} in {retry_delay:.2f}s (attempt {execution.retry_count})"
            )

            # Update statistics
            self.stats["tasks_retried"] += 1

            # Schedule retry
            asyncio.create_task(self._schedule_retry(task_id, retry_delay))

        else:
            # Mark as failed
            execution_time = 0.0
            if execution.started_at:
                execution_time = (time.time() - execution.started_at) * 1000

            task_result = TaskResult(
                task_id=task_id,
                success=False,
                error=error,
                execution_time_ms=execution_time,
                retry_count=execution.retry_count,
            )

            with self._lock:
                execution.state = TaskState.FAILED
                execution.completed_at = time.time()
                execution.result = task_result
                execution.status_message = f"Failed: {str(error)}"

                # Update statistics
                self.stats["tasks_failed"] += 1

            # Update progress
            self.progress_tracker.update_progress(task_id, 0.0, f"Failed: {str(error)}")

            # Handle dependent tasks (mark as skipped or failed)
            self._handle_failed_task_dependencies(task_id)

    async def _schedule_retry(self, task_id: str, delay: float) -> None:
        """Schedule a task retry after a delay."""
        await asyncio.sleep(delay)

        with self._lock:
            execution = self.tasks.get(task_id)
            if execution and execution.state == TaskState.RETRYING:
                execution.state = TaskState.QUEUED
                # Queue for execution
                try:
                    self.execution_queue.put_nowait(task_id)
                except asyncio.QueueFull:
                    logger.warning(
                        f"Execution queue full, retry for task {task_id} will wait"
                    )

    def _queue_dependent_tasks(self, completed_task_id: str) -> None:
        """Queue tasks that depend on the completed task."""
        with self._lock:
            for task_id, execution in self.tasks.items():
                if (
                    completed_task_id in execution.definition.dependencies
                    and execution.state == TaskState.PENDING
                ):
                    self._check_and_queue_task(task_id)

    def _handle_failed_task_dependencies(self, failed_task_id: str) -> None:
        """Handle tasks that depend on a failed task."""
        with self._lock:
            for task_id, execution in self.tasks.items():
                if (
                    failed_task_id in execution.definition.dependencies
                    and execution.state in [TaskState.PENDING, TaskState.QUEUED]
                ):

                    execution.state = TaskState.SKIPPED
                    execution.completed_at = time.time()
                    execution.status_message = (
                        f"Skipped due to failed dependency: {failed_task_id}"
                    )

                    logger.info(
                        f"Skipped task {task_id} due to failed dependency {failed_task_id}"
                    )

    async def wait_for_task(
        self, task_id: str, timeout: Optional[float] = None
    ) -> TaskResult:
        """Wait for a specific task to complete."""
        start_time = time.time()

        while True:
            with self._lock:
                execution = self.tasks.get(task_id)
                if not execution:
                    raise ValueError(f"Task not found: {task_id}")

                if execution.state in [
                    TaskState.COMPLETED,
                    TaskState.FAILED,
                    TaskState.SKIPPED,
                ]:
                    return execution.result

            # Check timeout
            if timeout and (time.time() - start_time) > timeout:
                raise asyncio.TimeoutError(
                    f"Task {task_id} did not complete within {timeout}s"
                )

            await asyncio.sleep(0.01)

    async def wait_for_batch(
        self, task_ids: List[str], timeout: Optional[float] = None
    ) -> Dict[str, TaskResult]:
        """Wait for multiple tasks to complete."""
        results = {}

        # Wait for all tasks
        tasks = []
        for task_id in task_ids:
            task = asyncio.create_task(self.wait_for_task(task_id, timeout))
            tasks.append((task_id, task))

        # Collect results
        for task_id, task in tasks:
            try:
                result = await task
                results[task_id] = result
            except Exception as e:
                logger.error(f"Error waiting for task {task_id}: {e}")
                results[task_id] = TaskResult(task_id=task_id, success=False, error=e)

        return results

    def cancel_task(self, task_id: str) -> bool:
        """Cancel a task if it's not yet completed."""
        with self._lock:
            execution = self.tasks.get(task_id)
            if not execution:
                return False

            if execution.state in [
                TaskState.COMPLETED,
                TaskState.FAILED,
                TaskState.CANCELLED,
            ]:
                return False

            # Cancel running task
            if task_id in self.running_tasks:
                running_task = self.running_tasks[task_id]
                running_task.cancel()

            execution.state = TaskState.CANCELLED
            execution.completed_at = time.time()
            execution.status_message = "Cancelled by user"

            logger.info(f"Cancelled task: {task_id}")
            return True

    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed status of a task."""
        with self._lock:
            execution = self.tasks.get(task_id)
            if not execution:
                return None

            status = {
                "task_id": task_id,
                "name": execution.definition.name,
                "state": execution.state.value,
                "progress": execution.progress,
                "status_message": execution.status_message,
                "created_at": execution.created_at,
                "started_at": execution.started_at,
                "completed_at": execution.completed_at,
                "retry_count": execution.retry_count,
                "max_retries": execution.definition.max_retries,
                "dependencies": list(execution.definition.dependencies),
                "dependents": list(execution.dependents),
                "priority": execution.definition.priority.value,
                "tags": list(execution.definition.tags),
            }

            if execution.result:
                status["result"] = {
                    "success": execution.result.success,
                    "execution_time_ms": execution.result.execution_time_ms,
                    "error": (
                        str(execution.result.error) if execution.result.error else None
                    ),
                }

            return status

    def get_orchestrator_status(self) -> Dict[str, Any]:
        """Get comprehensive orchestrator status."""
        with self._lock:
            state_counts = defaultdict(int)
            for execution in self.tasks.values():
                state_counts[execution.state.value] += 1

            return {
                "statistics": self.stats.copy(),
                "task_counts": dict(state_counts),
                "running_tasks": len(self.running_tasks),
                "queue_size": self.execution_queue.qsize(),
                "max_concurrent_tasks": self.max_concurrent_tasks,
                "total_tasks": len(self.tasks),
            }

    async def shutdown(self, timeout: float = 30.0) -> None:
        """Gracefully shutdown the orchestrator."""
        logger.info("Shutting down task orchestrator...")

        # Signal shutdown
        self._shutdown_event.set()

        # Cancel all running tasks
        with self._lock:
            running_tasks = list(self.running_tasks.values())

        for task in running_tasks:
            task.cancel()

        # Wait for tasks to complete or timeout
        if running_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*running_tasks, return_exceptions=True),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                logger.warning("Some tasks did not complete during shutdown")

        # Cancel executor task
        if self._executor_task and not self._executor_task.done():
            self._executor_task.cancel()
            try:
                await self._executor_task
            except asyncio.CancelledError:
                pass

        logger.info("Task orchestrator shutdown complete")

    def __del__(self):
        """Cleanup on destruction."""
        if self._executor_task and not self._executor_task.done():
            self._executor_task.cancel()


# Global async orchestrator instance
async_orchestrator = AsyncTaskOrchestrator()
