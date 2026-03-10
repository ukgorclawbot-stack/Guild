from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from loguru import logger

from core.resilience_primitives import Bulkhead, CircuitBreaker, ResilientExecutor, RetryPolicy


@dataclass
class WorkflowStep:
    step_id: str
    capability: str
    action: Callable[[], Any]
    timeout_s: Optional[float] = 30.0
    retry_policy: Optional[RetryPolicy] = None
    continue_on_error: bool = False


@dataclass
class StepResult:
    step_id: str
    status: str
    duration_ms: int
    error: Optional[str] = None
    output: Optional[Any] = None


class WorkflowOrchestrator:
    """
    Lightweight workflow orchestration with capability checks and resilience.

    Steps provide a capability name and an action to run if available.
    """

    def __init__(self, hub: Any) -> None:
        self.hub = hub
        self._breakers: Dict[str, CircuitBreaker] = {}
        self._bulkheads: Dict[str, Bulkhead] = {}
        self._default_retry = RetryPolicy()

    async def run_workflow(
        self,
        workflow_id: str,
        steps: List[WorkflowStep],
        *,
        correlation_id: Optional[str] = None,
    ) -> List[StepResult]:
        results: List[StepResult] = []
        await self._emit(
            "workflow.started", {"workflow_id": workflow_id}, correlation_id
        )

        for step in steps:
            providers = self.hub.plugin_manager.capabilities.get_providers(
                step.capability
            )
            if not providers:
                result = StepResult(
                    step_id=step.step_id,
                    status="skipped",
                    duration_ms=0,
                    error=f"Capability missing: {step.capability}",
                )
                results.append(result)
                await self._emit(
                    "workflow.step.skipped",
                    {"workflow_id": workflow_id, "step_id": step.step_id},
                    correlation_id,
                )
                continue

            executor = ResilientExecutor(
                circuit_breaker=self._breaker(step.capability),
                bulkhead=self._bulkhead(step.capability),
                retry_policy=step.retry_policy or self._default_retry,
            )
            started = time.time()
            try:
                output = await executor.run(step.action, timeout_s=step.timeout_s)
                result = StepResult(
                    step_id=step.step_id,
                    status="success",
                    duration_ms=int((time.time() - started) * 1000),
                    output=output,
                )
                results.append(result)
                await self._emit(
                    "workflow.step.completed",
                    {"workflow_id": workflow_id, "step_id": step.step_id},
                    correlation_id,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    f"Workflow {workflow_id} step {step.step_id} failed: {exc}"
                )
                result = StepResult(
                    step_id=step.step_id,
                    status="failed",
                    duration_ms=int((time.time() - started) * 1000),
                    error=str(exc),
                )
                results.append(result)
                await self._emit(
                    "workflow.step.failed",
                    {
                        "workflow_id": workflow_id,
                        "step_id": step.step_id,
                        "error": str(exc),
                    },
                    correlation_id,
                )
                if not step.continue_on_error:
                    break

        await self._emit(
            "workflow.completed",
            {
                "workflow_id": workflow_id,
                "results": [r.__dict__ for r in results],
            },
            correlation_id,
        )
        return results

    def _breaker(self, capability: str) -> CircuitBreaker:
        if capability not in self._breakers:
            self._breakers[capability] = CircuitBreaker()
        return self._breakers[capability]

    def _bulkhead(self, capability: str) -> Bulkhead:
        if capability not in self._bulkheads:
            self._bulkheads[capability] = Bulkhead()
        return self._bulkheads[capability]

    async def _emit(
        self, event_type: str, payload: Dict[str, Any], correlation_id: Optional[str]
    ) -> None:
        if not self.hub.events:
            return
        await self.hub.events.publish(
            event_type,
            payload,
            source_component="orchestrator",
            correlation_id=correlation_id,
        )
