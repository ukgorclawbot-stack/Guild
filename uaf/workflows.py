"""
Multi-Agent Workflow System for UAF

Enables complex task orchestration including:
- Sequential workflows (Task A → Task B → Task C)
- Parallel execution with aggregation
- Conditional routing based on results
- Progress tracking and partial results
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from enum import Enum
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

_MIN_ELAPSED_SECONDS = 0.001


class WorkflowStatus(Enum):
    """Workflow execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"  # Some tasks succeeded, some failed


class TaskStatus(Enum):
    """Individual task status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class WorkflowTask:
    """Single task in a workflow."""

    id: str
    description: str
    task_type: str
    depends_on: List[str] = field(default_factory=list)  # Task IDs this depends on
    condition: Optional[Callable[[Dict[str, Any]], bool]] = (
        None  # Conditional execution
    )
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Runtime state
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[Any] = None
    error: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None

    @property
    def elapsed_ms(self) -> float:
        """Calculate elapsed time in milliseconds."""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time) * 1000
        return 0.0


@dataclass
class WorkflowConfig:
    """Workflow configuration."""

    max_parallel: int = 3  # Max parallel tasks
    timeout_seconds: float = 300.0  # 5 minutes default
    fail_fast: bool = False  # Stop on first failure
    retry_failed: int = 0  # Number of retries for failed tasks
    aggregate_results: bool = True  # Collect all results


@dataclass
class WorkflowResult:
    """Workflow execution result."""

    status: WorkflowStatus
    tasks: List[WorkflowTask]
    results: Dict[str, Any] = field(default_factory=dict)  # Task ID → Result
    errors: Dict[str, str] = field(default_factory=dict)  # Task ID → Error
    metadata: Dict[str, Any] = field(default_factory=dict)
    total_elapsed_ms: float = 0.0

    @property
    def success_count(self) -> int:
        """Number of successful tasks."""
        return sum(1 for t in self.tasks if t.status == TaskStatus.COMPLETED)

    @property
    def failed_count(self) -> int:
        """Number of failed tasks."""
        return sum(1 for t in self.tasks if t.status == TaskStatus.FAILED)


class WorkflowEngine:
    """Execute multi-agent workflows with various execution strategies."""

    def __init__(self, orchestrator: Any, config: Optional[WorkflowConfig] = None):
        """Initialize workflow engine.

        Args:
            orchestrator: UnifiedAgentOrchestrator instance
            config: Workflow configuration
        """
        self.orchestrator = orchestrator
        self.config = config or WorkflowConfig()
        self.executor = ThreadPoolExecutor(max_workers=self.config.max_parallel)

    @staticmethod
    def _ensure_min_end_time(start_time: Optional[float], end_time: float) -> float:
        if start_time is None:
            return end_time
        if end_time - start_time <= 0:
            return start_time + _MIN_ELAPSED_SECONDS
        return end_time

    def execute_sequential(
        self, tasks: List[WorkflowTask], pass_results: bool = True
    ) -> WorkflowResult:
        """Execute tasks sequentially (A → B → C).

        Args:
            tasks: List of tasks to execute in order
            pass_results: Pass previous task results to next task

        Returns:
            WorkflowResult with execution details
        """
        start_time = time.time()
        results = {}
        errors = {}
        accumulated_context = {}

        for task in tasks:
            task.status = TaskStatus.RUNNING
            task.start_time = time.time()

            try:
                # Build request
                from .orchestrator import AgentRequest

                # Add previous results to context if enabled
                context = task.metadata.get("context", {})
                if pass_results:
                    context["previous_results"] = accumulated_context

                request = AgentRequest(
                    task_type=task.task_type,
                    description=task.description,
                    context=context,
                    preferred_agents=task.metadata.get("preferred_agents"),
                )

                # Execute
                result = self.orchestrator.execute(request)

                task.end_time = self._ensure_min_end_time(task.start_time, time.time())

                if result.ok:
                    task.status = TaskStatus.COMPLETED
                    task.result = result.output
                    results[task.id] = result.output
                    accumulated_context[task.id] = result.output
                else:
                    task.status = TaskStatus.FAILED
                    task.error = str(result.output)
                    errors[task.id] = str(result.output)

                    if self.config.fail_fast:
                        break

            except Exception as e:
                task.end_time = self._ensure_min_end_time(task.start_time, time.time())
                task.status = TaskStatus.FAILED
                task.error = str(e)
                errors[task.id] = str(e)

                if self.config.fail_fast:
                    break

        total_elapsed_ms = (time.time() - start_time) * 1000
        if total_elapsed_ms <= 0:
            total_elapsed_ms = max(
                (t.elapsed_ms for t in tasks),
                default=0.0,
            )
            total_elapsed_ms = max(total_elapsed_ms, 1.0)

        # Determine overall status
        if all(t.status == TaskStatus.COMPLETED for t in tasks):
            status = WorkflowStatus.COMPLETED
        elif any(t.status == TaskStatus.FAILED for t in tasks):
            if any(t.status == TaskStatus.COMPLETED for t in tasks):
                status = WorkflowStatus.PARTIAL
            else:
                status = WorkflowStatus.FAILED
        else:
            status = WorkflowStatus.PENDING

        return WorkflowResult(
            status=status,
            tasks=tasks,
            results=results,
            errors=errors,
            total_elapsed_ms=total_elapsed_ms,
        )

    def execute_parallel(
        self,
        tasks: List[WorkflowTask],
        aggregator: Optional[Callable[[List[Any]], Any]] = None,
    ) -> WorkflowResult:
        """Execute tasks in parallel with optional aggregation.

        Args:
            tasks: List of tasks to execute concurrently
            aggregator: Function to combine results (e.g., lambda results: "\n\n".join(results))

        Returns:
            WorkflowResult with execution details
        """
        start_time = time.time()
        results = {}
        errors = {}

        def execute_task(task: WorkflowTask):
            """Execute single task."""
            task.status = TaskStatus.RUNNING
            task.start_time = time.time()

            try:
                from .orchestrator import AgentRequest

                request = AgentRequest(
                    task_type=task.task_type,
                    description=task.description,
                    context=task.metadata.get("context", {}),
                    preferred_agents=task.metadata.get("preferred_agents"),
                )

                result = self.orchestrator.execute(request)
                task.end_time = self._ensure_min_end_time(task.start_time, time.time())

                if result.ok:
                    task.status = TaskStatus.COMPLETED
                    task.result = result.output
                    return task.id, result.output, None
                else:
                    task.status = TaskStatus.FAILED
                    task.error = str(result.output)
                    return task.id, None, str(result.output)

            except Exception as e:
                task.end_time = self._ensure_min_end_time(task.start_time, time.time())
                task.status = TaskStatus.FAILED
                task.error = str(e)
                return task.id, None, str(e)

        # Submit all tasks
        futures = {self.executor.submit(execute_task, task): task for task in tasks}

        # Collect results
        for future in as_completed(futures):
            task_id, result, error = future.result()
            if result is not None:
                results[task_id] = result
            if error is not None:
                errors[task_id] = error

        total_elapsed_ms = (time.time() - start_time) * 1000
        if total_elapsed_ms <= 0:
            total_elapsed_ms = max(
                (t.elapsed_ms for t in tasks),
                default=0.0,
            )
            total_elapsed_ms = max(total_elapsed_ms, 1.0)

        # Aggregate if requested
        aggregated_result = None
        if aggregator and results:
            try:
                aggregated_result = aggregator(list(results.values()))
            except Exception as e:
                errors["aggregation"] = str(e)

        # Determine status
        if all(t.status == TaskStatus.COMPLETED for t in tasks):
            status = WorkflowStatus.COMPLETED
        elif all(t.status == TaskStatus.FAILED for t in tasks):
            status = WorkflowStatus.FAILED
        else:
            status = WorkflowStatus.PARTIAL

        workflow_metadata = {}
        if aggregated_result:
            workflow_metadata["aggregated"] = aggregated_result

        return WorkflowResult(
            status=status,
            tasks=tasks,
            results=results,
            errors=errors,
            metadata=workflow_metadata,
            total_elapsed_ms=total_elapsed_ms,
        )

    def execute_dag(self, tasks: List[WorkflowTask]) -> WorkflowResult:
        """Execute tasks as a directed acyclic graph (DAG) based on dependencies.

        Args:
            tasks: List of tasks with dependency information

        Returns:
            WorkflowResult with execution details
        """
        start_time = time.time()
        results = {}
        errors = {}

        # Build dependency graph
        ready_tasks = [t for t in tasks if not t.depends_on]
        completed_ids = set()

        while ready_tasks or (
            len(completed_ids) < len(tasks)
            and any(t.status == TaskStatus.PENDING for t in tasks)
        ):

            if not ready_tasks:
                # Check for newly ready tasks
                for task in tasks:
                    if task.status == TaskStatus.PENDING and all(
                        dep_id in completed_ids for dep_id in task.depends_on
                    ):

                        # Check condition if present
                        if task.condition and not task.condition(results):
                            task.status = TaskStatus.SKIPPED
                            completed_ids.add(task.id)
                            continue

                        ready_tasks.append(task)

            if not ready_tasks:
                break

            # Execute ready tasks in parallel (up to max_parallel)
            batch = ready_tasks[: self.config.max_parallel]
            ready_tasks = ready_tasks[self.config.max_parallel :]

            futures = {}
            for task in batch:

                def execute_dag_task(t: WorkflowTask):
                    t.status = TaskStatus.RUNNING
                    t.start_time = time.time()

                    try:
                        from .orchestrator import AgentRequest

                        # Gather results from dependencies
                        dep_results = {
                            dep_id: results.get(dep_id) for dep_id in t.depends_on
                        }
                        context = t.metadata.get("context", {})
                        context["dependencies"] = dep_results

                        request = AgentRequest(
                            task_type=t.task_type,
                            description=t.description,
                            context=context,
                            preferred_agents=t.metadata.get("preferred_agents"),
                        )

                        result = self.orchestrator.execute(request)
                        t.end_time = self._ensure_min_end_time(
                            t.start_time, time.time()
                        )

                        if result.ok:
                            t.status = TaskStatus.COMPLETED
                            t.result = result.output
                            return t.id, result.output, None
                        else:
                            t.status = TaskStatus.FAILED
                            t.error = str(result.output)
                            return t.id, None, str(result.output)

                    except Exception as e:
                        t.end_time = self._ensure_min_end_time(
                            t.start_time, time.time()
                        )
                        t.status = TaskStatus.FAILED
                        t.error = str(e)
                        return t.id, None, str(e)

                future = self.executor.submit(execute_dag_task, task)
                futures[future] = task

            # Wait for batch to complete
            for future in as_completed(futures):
                task_id, result, error = future.result()
                completed_ids.add(task_id)

                if result is not None:
                    results[task_id] = result
                if error is not None:
                    errors[task_id] = error

                    if self.config.fail_fast:
                        ready_tasks.clear()
                        break

        total_elapsed_ms = (time.time() - start_time) * 1000
        if total_elapsed_ms <= 0:
            total_elapsed_ms = max(
                (t.elapsed_ms for t in tasks),
                default=0.0,
            )
            total_elapsed_ms = max(total_elapsed_ms, 1.0)

        # Determine status
        if all(t.status in [TaskStatus.COMPLETED, TaskStatus.SKIPPED] for t in tasks):
            status = WorkflowStatus.COMPLETED
        elif all(t.status == TaskStatus.FAILED for t in tasks):
            status = WorkflowStatus.FAILED
        else:
            status = WorkflowStatus.PARTIAL

        return WorkflowResult(
            status=status,
            tasks=tasks,
            results=results,
            errors=errors,
            total_elapsed_ms=total_elapsed_ms,
        )

    def execute_map_reduce(
        self,
        input_data: List[Any],
        map_task_type: str,
        map_description_template: str,
        reduce_fn: Callable[[List[Any]], Any],
    ) -> WorkflowResult:
        """Execute map-reduce workflow.

        Args:
            input_data: List of inputs to process
            map_task_type: Task type for map phase
            map_description_template: Template with {input} placeholder
            reduce_fn: Function to reduce map results

        Returns:
            WorkflowResult with reduced result
        """
        # Map phase
        map_tasks = []
        for i, data in enumerate(input_data):
            task = WorkflowTask(
                id=f"map_{i}",
                description=map_description_template.format(input=data),
                task_type=map_task_type,
                metadata={"input": data},
            )
            map_tasks.append(task)

        map_result = self.execute_parallel(map_tasks)

        # Reduce phase
        if map_result.status != WorkflowStatus.FAILED:
            try:
                reduced = reduce_fn(list(map_result.results.values()))
                map_result.metadata["reduced"] = reduced
            except Exception as e:
                map_result.errors["reduce"] = str(e)
                map_result.status = WorkflowStatus.PARTIAL

        return map_result

    def close(self):
        """Shutdown executor."""
        self.executor.shutdown(wait=True)


# Helper functions for common workflow patterns


def create_research_workflow(topics: List[str]) -> List[WorkflowTask]:
    """Create a parallel research workflow."""
    tasks = []
    for i, topic in enumerate(topics):
        task = WorkflowTask(
            id=f"research_{i}",
            description=f"Research {topic} and provide a comprehensive summary",
            task_type="research",
            metadata={"topic": topic},
        )
        tasks.append(task)
    return tasks


def create_code_review_workflow(code: str) -> List[WorkflowTask]:
    """Create sequential code review workflow."""
    return [
        WorkflowTask(
            id="analyze",
            description=f"Analyze this code for bugs and issues:\n\n{code}",
            task_type="review",
        ),
        WorkflowTask(
            id="suggest",
            description="Based on the analysis, suggest improvements",
            task_type="code",
            depends_on=["analyze"],
        ),
        WorkflowTask(
            id="refactor",
            description="Refactor the code with improvements",
            task_type="code",
            depends_on=["suggest"],
        ),
    ]


def create_content_pipeline(topic: str) -> List[WorkflowTask]:
    """Create content generation pipeline (outline → draft → polish)."""
    return [
        WorkflowTask(
            id="outline",
            description=f"Create a detailed outline for: {topic}",
            task_type="chat",
        ),
        WorkflowTask(
            id="draft",
            description="Write a full draft based on the outline",
            task_type="chat",
            depends_on=["outline"],
        ),
        WorkflowTask(
            id="polish",
            description="Polish and improve the draft",
            task_type="chat",
            depends_on=["draft"],
        ),
    ]
