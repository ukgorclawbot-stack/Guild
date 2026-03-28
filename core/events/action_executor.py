"""
Action Executor - Executes remediation actions from action plans.

Implements:
- Action execution with retries and rollback
- Service-specific action handlers
- Execution result tracking
- Failure recovery mechanisms
"""

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Dict, Callable, List
from enum import Enum


class ExecutionResult(Enum):
    """Result status of action execution."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    PARTIAL_SUCCESS = "partial_success"


@dataclass
class ActionExecution:
    """Record of an action execution attempt."""

    execution_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    action_id: str = ""
    action_type: str = ""
    target_service: str = ""
    target_region: str = ""
    result: ExecutionResult = ExecutionResult.PENDING
    attempts: int = 0
    max_attempts: int = 3
    response_data: Dict = field(default_factory=dict)
    error_message: Optional[str] = None
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    completed_at: Optional[str] = None
    duration_ms: int = 0

    def to_dict(self) -> Dict:
        """Serialize to dict."""
        d = asdict(self)
        d["result"] = self.result.value
        return d


@dataclass
class ExecutionMetrics:
    """Metrics for action execution."""

    total_actions: int = 0
    successful_actions: int = 0
    failed_actions: int = 0
    partial_success_actions: int = 0
    rolled_back_actions: int = 0
    total_duration_ms: int = 0
    avg_duration_ms: float = 0.0
    success_rate: float = 0.0


class ActionExecutor:
    """
    Executes remediation actions from action plans.

    Features:
    - Retry logic with exponential backoff
    - Service-specific handlers
    - Rollback capabilities
    - Execution result tracking
    """

    def __init__(self):
        self._executions: Dict[str, ActionExecution] = {}
        self._handlers: Dict[str, Callable] = {}
        self._rollback_handlers: Dict[str, Callable] = {}
        self._max_retries = 3
        self._retry_delay_ms = 1000

    def register_action_handler(
        self, action_type: str, handler: Callable[[Dict], Dict]
    ) -> None:
        """
        Register handler for specific action type.

        Handler should accept action params and return response dict.
        """
        self._handlers[action_type] = handler

    def register_rollback_handler(
        self, action_type: str, handler: Callable[[Dict], None]
    ) -> None:
        """Register rollback handler for action type."""
        self._rollback_handlers[action_type] = handler

    def execute_action(
        self,
        action_id: str,
        action_type: str,
        target_service: str,
        target_region: str,
        parameters: Dict,
        severity: str = "warning",
    ) -> ActionExecution:
        """
        Execute a remediation action.

        Args:
            action_id: Unique action identifier
            action_type: Type of action (scale, isolate, cache_flush, etc.)
            target_service: Service to apply action to
            target_region: Region name
            parameters: Action-specific parameters
            severity: Action severity (critical, warning, info)

        Returns:
            ActionExecution record with result
        """
        execution = ActionExecution(
            action_id=action_id,
            action_type=action_type,
            target_service=target_service,
            target_region=target_region,
        )
        self._executions[execution.execution_id] = execution

        # Try execution with retries
        execution.result = ExecutionResult.IN_PROGRESS

        for attempt in range(self._max_retries):
            execution.attempts = attempt + 1

            try:
                # Get handler for action type
                if action_type not in self._handlers:
                    raise ValueError(
                        f"No handler registered for action type: {action_type}"
                    )

                handler = self._handlers[action_type]

                # Prepare handler params
                handler_params = {
                    "action_id": action_id,
                    "target_service": target_service,
                    "target_region": target_region,
                    "parameters": parameters,
                    "severity": severity,
                    "attempt": attempt + 1,
                }

                # Execute
                response = handler(handler_params)

                # Validate response
                if response.get("success", False):
                    execution.result = ExecutionResult.SUCCESS
                    execution.response_data = response
                    execution.completed_at = datetime.utcnow().isoformat() + "Z"
                    return execution
                else:
                    # Partial success or failure
                    error = response.get("error", "Unknown error")
                    is_retriable = response.get("retriable", False)

                    if is_retriable and attempt < self._max_retries - 1:
                        # Retry
                        continue
                    else:
                        # Final failure
                        execution.result = ExecutionResult.FAILED
                        execution.error_message = error
                        execution.response_data = response
                        execution.completed_at = datetime.utcnow().isoformat() + "Z"
                        return execution

            except Exception as e:
                error_msg = str(e)

                if attempt < self._max_retries - 1:
                    # Retry on exception
                    continue
                else:
                    # Final failure
                    execution.result = ExecutionResult.FAILED
                    execution.error_message = error_msg
                    execution.completed_at = datetime.utcnow().isoformat() + "Z"
                    return execution

        execution.result = ExecutionResult.FAILED
        execution.error_message = "Max retries exceeded"
        execution.completed_at = datetime.utcnow().isoformat() + "Z"
        return execution

    def rollback_action(self, execution_id: str) -> bool:
        """
        Rollback an executed action.

        Returns:
            True if rollback successful, False otherwise
        """
        if execution_id not in self._executions:
            return False

        execution = self._executions[execution_id]

        if execution.result != ExecutionResult.SUCCESS:
            return False  # Only rollback successful executions

        action_type = execution.action_type
        if action_type not in self._rollback_handlers:
            return False  # No rollback handler available

        try:
            handler = self._rollback_handlers[action_type]
            handler(
                {
                    "action_id": execution.action_id,
                    "target_service": execution.target_service,
                    "target_region": execution.target_region,
                    "response_data": execution.response_data,
                }
            )

            execution.result = ExecutionResult.ROLLED_BACK
            return True
        except Exception:
            return False

    def get_execution(self, execution_id: str) -> Optional[ActionExecution]:
        """Get execution record by ID."""
        return self._executions.get(execution_id)

    def get_executions_by_action(self, action_id: str) -> List[ActionExecution]:
        """Get all executions for a specific action."""
        return [e for e in self._executions.values() if e.action_id == action_id]

    def get_executions_by_service(self, service: str) -> List[ActionExecution]:
        """Get all executions for a specific service."""
        return [e for e in self._executions.values() if e.target_service == service]

    def get_metrics(self) -> ExecutionMetrics:
        """Calculate execution metrics."""
        metrics = ExecutionMetrics(total_actions=len(self._executions))

        if metrics.total_actions == 0:
            return metrics

        total_duration = 0
        for execution in self._executions.values():
            if execution.result == ExecutionResult.SUCCESS:
                metrics.successful_actions += 1
            elif execution.result == ExecutionResult.FAILED:
                metrics.failed_actions += 1
            elif execution.result == ExecutionResult.PARTIAL_SUCCESS:
                metrics.partial_success_actions += 1
            elif execution.result == ExecutionResult.ROLLED_BACK:
                metrics.rolled_back_actions += 1

            if execution.completed_at:
                total_duration += execution.duration_ms

        metrics.total_duration_ms = total_duration
        if metrics.total_actions > 0:
            metrics.avg_duration_ms = total_duration / metrics.total_actions
            metrics.success_rate = metrics.successful_actions / metrics.total_actions

        return metrics

    def get_stats(self) -> Dict:
        """Get executor statistics."""
        metrics = self.get_metrics()
        return {
            "total_executions": metrics.total_actions,
            "successful": metrics.successful_actions,
            "failed": metrics.failed_actions,
            "partial_success": metrics.partial_success_actions,
            "rolled_back": metrics.rolled_back_actions,
            "success_rate": metrics.success_rate,
            "avg_duration_ms": metrics.avg_duration_ms,
            "total_duration_ms": metrics.total_duration_ms,
            "registered_handlers": len(self._handlers),
            "registered_rollback_handlers": len(self._rollback_handlers),
        }


# Global singleton
_executor_instance: Optional[ActionExecutor] = None


def get_executor() -> ActionExecutor:
    """Get or create global ActionExecutor instance."""
    global _executor_instance
    if _executor_instance is None:
        _executor_instance = ActionExecutor()
    return _executor_instance
