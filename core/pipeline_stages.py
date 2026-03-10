"""Pipeline Stages Module - Defines and manages pipeline execution stages.

Handles stage definitions, execution order, and stage transitions.
Part of AAS-242 infrastructure enhancement.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Callable, Any
from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class StageStatus(Enum):
    """Stage execution status."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


@dataclass
class StageResult:
    """Result of stage execution."""

    stage_name: str
    status: StageStatus
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_ms: float = 0.0
    output: Optional[Any] = None
    error: Optional[str] = None
    retry_count: int = 0


@dataclass
class PipelineStage:
    """Definition of a pipeline stage."""

    name: str
    handler: Callable
    timeout_seconds: float = 300.0
    max_retries: int = 0
    skip_on_fail: bool = False
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)


class PipelineStageManager(LifecycleStateMixin):
    """Manages pipeline stages and execution."""

    def __init__(self):
        """Initialize stage manager."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self._stages: Dict[str, PipelineStage] = {}
        self._results: Dict[str, StageResult] = {}
        self._execution_order: List[str] = []
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        """Return manager status payload."""
        failed_count = sum(
            1 for result in self._results.values() if result.status == StageStatus.FAILED
        )
        health_status = HealthStatus.DEGRADED if failed_count > 0 else HealthStatus.HEALTHY
        payload = (
            StatusPayloadBuilder(service_name="PipelineStageManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("registered_stages", len(self._stages))
            .with_metric("execution_order_count", len(self._execution_order))
            .with_metric("stage_results", len(self._results))
            .with_metric("failed_stage_results", failed_count)
            .build()
        )
        payload["type"] = "PipelineStageManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        """Perform health checks for pipeline stage manager."""
        failed_count = sum(
            1 for result in self._results.values() if result.status == StageStatus.FAILED
        )
        checks = {
            "stage_registry_accessible": isinstance(self._stages, dict),
            "results_registry_accessible": isinstance(self._results, dict),
            "execution_order_accessible": isinstance(self._execution_order, list),
            "no_failed_stage_results": failed_count == 0,
        }
        is_healthy = (
            checks["stage_registry_accessible"]
            and checks["results_registry_accessible"]
            and checks["execution_order_accessible"]
        )
        status = HealthStatus.HEALTHY if failed_count == 0 else HealthStatus.DEGRADED
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"PipelineStageManager managing {len(self._stages)} stage(s)",
            checks=checks,
        )

    def register_stage(
        self,
        name: str,
        handler: Callable,
        timeout_seconds: float = 300.0,
        max_retries: int = 0,
        skip_on_fail: bool = False,
        dependencies: Optional[List[str]] = None,
        metadata: Optional[Dict] = None,
    ) -> PipelineStage:
        """Register a pipeline stage.

        Args:
            name: Stage name
            handler: Callable to execute
            timeout_seconds: Execution timeout
            max_retries: Maximum retry attempts
            skip_on_fail: Skip subsequent stages if failed
            dependencies: List of dependent stage names
            metadata: Optional metadata

        Returns:
            Registered pipeline stage
        """
        stage = PipelineStage(
            name=name,
            handler=handler,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            skip_on_fail=skip_on_fail,
            dependencies=dependencies or [],
            metadata=metadata or {},
        )

        self._stages[name] = stage
        logger.info(f"Registered stage: {name}")
        return stage

    def calculate_execution_order(self) -> List[str]:
        """Calculate topologically sorted execution order.

        Returns:
            List of stage names in execution order
        """
        visited = set()
        order = []

        def visit(stage_name: str) -> bool:
            if stage_name in visited:
                return True

            visited.add(stage_name)

            if stage_name not in self._stages:
                logger.error(f"Stage not found: {stage_name}")
                return False

            stage = self._stages[stage_name]

            # Visit dependencies first
            for dep in stage.dependencies:
                if not visit(dep):
                    return False

            order.append(stage_name)
            return True

        for stage_name in self._stages:
            if stage_name not in visited:
                if not visit(stage_name):
                    logger.error("Circular dependency detected")
                    return []

        self._execution_order = order
        return order

    def execute_stage(
        self, stage_name: str, context: Optional[Dict] = None
    ) -> StageResult:
        """Execute a single stage.

        Args:
            stage_name: Stage to execute
            context: Execution context

        Returns:
            Stage execution result
        """
        if stage_name not in self._stages:
            return StageResult(
                stage_name=stage_name,
                status=StageStatus.FAILED,
                error=f"Stage not found: {stage_name}",
            )

        stage = self._stages[stage_name]
        result = StageResult(stage_name=stage_name, status=StageStatus.PENDING)
        result.start_time = datetime.now()

        retry_count = 0
        last_error = None

        while retry_count <= stage.max_retries:
            try:
                result.status = StageStatus.RUNNING
                result.retry_count = retry_count

                # Execute stage handler
                output = stage.handler(context or {})

                result.output = output
                result.status = StageStatus.SUCCESS
                break

            except Exception as e:
                last_error = str(e)
                retry_count += 1

                if retry_count <= stage.max_retries:
                    result.status = StageStatus.RETRYING
                    logger.warning(
                        f"Stage {stage_name} failed, retry {retry_count}/{stage.max_retries}"
                    )
                else:
                    result.status = StageStatus.FAILED
                    result.error = last_error
                    logger.error(
                        f"Stage {stage_name} failed after {retry_count} retries: {last_error}"
                    )

        result.end_time = datetime.now()
        if result.start_time:
            result.duration_ms = (
                result.end_time - result.start_time
            ).total_seconds() * 1000
            if result.duration_ms <= 0:
                result.duration_ms = 1.0

        self._results[stage_name] = result
        return result

    def execute_pipeline(
        self, context: Optional[Dict] = None, stop_on_failure: bool = False
    ) -> Dict[str, StageResult]:
        """Execute entire pipeline.

        Args:
            context: Execution context
            stop_on_failure: Stop on first failure

        Returns:
            Dictionary of stage results
        """
        if not self._execution_order:
            self.calculate_execution_order()

        results = {}

        for stage_name in self._execution_order:
            stage = self._stages[stage_name]

            # Check dependencies
            failed_deps = []
            for dep in stage.dependencies:
                dep_result = self._results.get(dep)
                if dep_result and dep_result.status in {
                    StageStatus.FAILED,
                    StageStatus.SKIPPED,
                }:
                    failed_deps.append(dep)

            if failed_deps:
                result = StageResult(
                    stage_name=stage_name,
                    status=StageStatus.SKIPPED,
                    error=f"Dependency failed: {', '.join(failed_deps)}",
                )
                self._results[stage_name] = result
                results[stage_name] = result
                continue

            # Execute stage
            result = self.execute_stage(stage_name, context)
            results[stage_name] = result

            if result.status == StageStatus.FAILED and (
                stop_on_failure or stage.skip_on_fail
            ):
                logger.warning(f"Pipeline stopped at stage {stage_name}")
                # Mark remaining stages as skipped to provide a complete result map.
                remaining = self._execution_order[
                    self._execution_order.index(stage_name) + 1 :
                ]
                for pending in remaining:
                    if pending in results:
                        continue
                    skip_result = StageResult(
                        stage_name=pending,
                        status=StageStatus.SKIPPED,
                        error="Stopped on failure",
                    )
                    self._results[pending] = skip_result
                    results[pending] = skip_result
                break

        return results

    def get_stage_result(self, stage_name: str) -> Optional[StageResult]:
        """Get result of executed stage.

        Args:
            stage_name: Stage name

        Returns:
            Stage result or None
        """
        return self._results.get(stage_name)

    def get_pipeline_summary(self) -> Dict:
        """Get summary of pipeline execution.

        Returns:
            Summary dictionary
        """
        total = len(self._results)
        successful = sum(
            1 for r in self._results.values() if r.status == StageStatus.SUCCESS
        )
        failed = sum(
            1 for r in self._results.values() if r.status == StageStatus.FAILED
        )
        skipped = sum(
            1 for r in self._results.values() if r.status == StageStatus.SKIPPED
        )
        total_duration = sum(r.duration_ms for r in self._results.values())

        return {
            "total_stages": total,
            "successful": successful,
            "failed": failed,
            "skipped": skipped,
            "success_rate": (successful / total * 100) if total > 0 else 0,
            "total_duration_ms": total_duration,
            "avg_stage_duration_ms": total_duration / total if total > 0 else 0,
        }

    def get_failed_stages(self) -> List[str]:
        """Get names of failed stages.

        Returns:
            List of failed stage names
        """
        return [
            name
            for name, result in self._results.items()
            if result.status == StageStatus.FAILED
        ]

    def retry_failed_stages(
        self, context: Optional[Dict] = None
    ) -> Dict[str, StageResult]:
        """Retry failed stages.

        Args:
            context: Execution context

        Returns:
            Dictionary of retry results
        """
        results = {}
        failed_stages = self.get_failed_stages()

        for stage_name in failed_stages:
            # Reset result
            if stage_name in self._results:
                del self._results[stage_name]

            result = self.execute_stage(stage_name, context)
            results[stage_name] = result

        return results

    def list_stages(self) -> List[Dict]:
        """List all registered stages.

        Returns:
            List of stage information
        """
        return [
            {
                "name": name,
                "dependencies": stage.dependencies,
                "timeout": stage.timeout_seconds,
                "max_retries": stage.max_retries,
            }
            for name, stage in self._stages.items()
        ]

    def clear_results(self) -> int:
        """Clear all execution results.

        Returns:
            Number of results cleared
        """
        count = len(self._results)
        self._results.clear()
        return count
