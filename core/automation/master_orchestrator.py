from __future__ import annotations

"""Master orchestrator for end-to-end automation workflows."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger

from core.automation.integration_engine import IntegrationEngine, PipelineRun
from core.automation.implementationengine import ImplementationEngine


@dataclass
class OrchestrationResult:
    run_id: str
    goal: str
    status: str
    quest_id: Optional[str] = None
    task_ids: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class MasterOrchestrator:
    """
    High-level orchestration entry point for the automation stack.

    Coordinates decomposition, optional batching, and implementation.
    """

    def __init__(
        self,
        hub: Any,
        *,
        integration_engine: Optional[IntegrationEngine] = None,
        implementation_engine: Optional[ImplementationEngine] = None,
        implement_mode: str = "codegen",
    ) -> None:
        self.hub = hub
        self.integration_engine = (
            integration_engine
            or getattr(hub, "integration_engine", None)
            or IntegrationEngine(hub)
        )
        self.implementation_engine = implementation_engine or ImplementationEngine(hub)
        self.implement_mode = implement_mode
        self._implement_handler_registered = False

    async def run_goal(
        self,
        goal: str,
        *,
        priority: str = "medium",
        task_type: str = "feature",
        batch: Optional[bool] = None,
        wait_for_batch: bool = False,
        implement: bool = False,
        validate: bool = False,
        deploy: bool = False,
        notify: bool = False,
        dry_run: bool = False,
        implement_apply: Optional[bool] = None,
        implement_dry_run: Optional[bool] = None,
    ) -> OrchestrationResult:
        if implement and self.implement_mode == "codegen":
            self._register_codegen_implementer()

        resolved_batch = batch
        if resolved_batch is None:
            resolved_batch = (
                False if implement and self.implement_mode == "codegen" else True
            )

        run: PipelineRun = await self.integration_engine.run_pipeline(
            goal,
            priority=priority,
            task_type=task_type,
            batch=resolved_batch,
            wait_for_batch=wait_for_batch,
            implement=implement,
            validate=validate,
            deploy=deploy,
            notify=notify,
            dry_run=dry_run,
        )

        if implement_apply is not None:
            run.metadata["implement_apply"] = implement_apply
        if implement_dry_run is not None:
            run.metadata["implement_dry_run"] = implement_dry_run
        if self.implement_mode:
            run.metadata["implement_mode"] = self.implement_mode

        self.integration_engine._persist_pipeline_run(run)

        return OrchestrationResult(
            run_id=run.run_id,
            goal=run.goal,
            status=run.status.value,
            quest_id=run.quest_id,
            task_ids=list(run.task_ids),
            errors=list(run.errors),
            metadata=dict(run.metadata),
        )

    def _register_codegen_implementer(self) -> None:
        if self._implement_handler_registered:
            return
        logger.info("MasterOrchestrator registering codegen implement stage handler")
        self.integration_engine.register_stage_handler(
            "implement", self.implementation_engine.run_pipeline_stage
        )
        self._implement_handler_registered = True
