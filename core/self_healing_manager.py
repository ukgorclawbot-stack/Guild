from typing import Optional, Any, Dict
from loguru import logger
import json

from core.workspace_manager import WorkspaceCoordinator
from core.knowledge_manager import KnowledgeManager
from core.config import AASConfig, load_config
from core.agentic_self_healing_protocol import AgenticSelfHealingProtocol
from core.db_manager import DatabaseManager

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class SelfHealingManager(AgenticSelfHealingProtocol, LifecycleStateMixin):
    """
    Orchestrates automated recovery from environment and UI failures.

    Extends AgenticSelfHealingProtocol with:
    - Multi-modal error analysis
    - Knowledge graph integration
    - Autonomous remediation
    - Failure prediction
    - Learning feedback loops

    Uses KnowledgeManager to find solutions and WorkspaceCoordinator for diagnostics.
    """

    def __init__(
        self,
        config: Optional[AASConfig] = None,
        workspace: Optional[WorkspaceCoordinator] = None,
        knowledge: Optional[KnowledgeManager] = None,
        db: Optional[DatabaseManager] = None,
    ):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.config = config or load_config()
        self.workspace = workspace or WorkspaceCoordinator()
        self.knowledge = knowledge or KnowledgeManager(config=self.config)

        # Initialize parent class (AgenticSelfHealingProtocol)
        super().__init__(
            config=self.config,
            workspace=self.workspace,
            knowledge=self.knowledge,
            db=db,
        )
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        payload = (
            StatusPayloadBuilder(service_name="SelfHealingManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("error_signatures", len(self.error_signatures))
            .with_metric("recovery_patterns", len(self.recovery_patterns))
            .with_metric("workspace_available", self.workspace is not None)
            .with_metric("knowledge_available", self.knowledge is not None)
            .build()
        )
        payload["type"] = "SelfHealingManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "workspace_accessible": self.workspace is not None,
            "knowledge_accessible": self.knowledge is not None,
            "error_registry_accessible": isinstance(self.error_signatures, dict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="SelfHealingManager ready for error recovery",
            checks=checks,
        )

    def handle_failure(
        self, error_message: str, task_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Attempt to heal a failure.
        1. Capture diagnostics.
        2. Search knowledge graph for solutions.
        3. Apply automated recovery (e.g., re-queueing).
        """
        logger.warning(f"Self-healing triggered for error: {error_message[:100]}...")

        # 1. Capture diagnostics
        diag_path = self.workspace.capture_diagnostic_pack(task_id=task_id)

        # 2. Search for solutions
        solutions = self.knowledge.find_solutions(error_message)

        # 3. Automated Recovery Logic
        healed = False
        recovery_action = None

        if task_id:
            # If a task failed, mark it as failed in DB and potentially re-queue
            try:
                from core.db_manager import get_db_manager
                from core.db_models import Task, TaskStatus

                db = get_db_manager()
                with db.get_session() as session:
                    task = session.query(Task).filter(Task.id == task_id).first()
                    if task:
                        task.status = TaskStatus.FAILED
                        # Simple recovery: if it's a transient error, re-queue once
                        if (
                            "timeout" in error_message.lower()
                            or "rate limit" in error_message.lower()
                        ):
                            task.status = TaskStatus.QUEUED
                            recovery_action = "Re-queued due to transient error"
                            healed = True
                        session.commit()
            except Exception as e:
                logger.error(f"Failed to update task status during healing: {e}")

        result = {
            "error": error_message,
            "diagnostic_pack": diag_path,
            "suggested_solutions": solutions,
            "healed": healed,
            "recovery_action": recovery_action,
        }

        if healed:
            logger.success(f"Self-healing applied: {recovery_action}")
        elif solutions:
            logger.info(
                f"Found {len(solutions)} potential solutions in knowledge graph."
            )

            # Autonomous Patching: If a high-confidence solution exists, attempt to apply it
            if len(solutions) == 1 and task_id:
                logger.info(
                    f"Attempting autonomous patch for {task_id} based on knowledge graph..."
                )
                try:
                    from core.managers import ManagerHub

                    hub = ManagerHub.create(config=self.config)
                    solution = solutions[0]["content"]

                    # If the solution looks like a module reload instruction
                    if "reload" in solution.lower():
                        import re

                        match = re.search(
                            r"reload\s+([\w\.]+)", solution, re.IGNORECASE
                        )
                        if match:
                            module_to_reload = match.group(1)
                            hub.patch.reload_module(module_to_reload)
                            recovery_action = (
                                f"Auto-patched: reloaded module {module_to_reload}"
                            )
                            healed = True
                except Exception as pe:
                    logger.warning(f"Autonomous patching failed: {pe}")

        else:
            logger.info(
                "No matching solutions found. Manual intervention may be required."
            )

        return result

    def wrap_execute(self, func, *args, **kwargs):
        """
        Safe execution wrapper that triggers self-healing on failure.
        """
        try:
            return func(*args, **kwargs)
        except Exception as e:
            error_msg = str(e)
            task_id = kwargs.get("task_id")
            healing_result = self.handle_failure(error_msg, task_id=task_id)

            # Re-raise with healing context
            raise RuntimeError(
                f"Execution failed. Self-healing context: {json.dumps(healing_result)}"
            ) from e
