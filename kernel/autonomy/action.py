# Phase 4 Action Execution & Durability

from typing import Dict, Optional, Any, Callable
from kernel.autonomy.models import Action
from kernel.autonomy.constants import ActionState
from kernel.autonomy.exceptions import ActionError, ExecutionError


class ActionExecutor:
    """Executes actions with durability integration"""

    def __init__(self, timeout_seconds: int = 60, max_retries: int = 3):
        """Initialize action executor

        Args:
            timeout_seconds: Action execution timeout
            max_retries: Maximum retry attempts
        """
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._execution_log: Dict[str, Action] = {}

    def execute_action(self, action: Action) -> Any:
        """Execute action with durability

        Args:
            action: Action to execute

        Returns:
            Execution result

        Raises:
            ExecutionError: If execution fails
        """
        if action.state != ActionState.PENDING:
            raise ActionError(f"Cannot execute action in {action.state} state")

        if not action.executor_fn:
            raise ActionError("Action has no executor function")

        # Log before execution (write-ahead logging)
        self._log_action_start(action)

        # Start action
        action.start()

        try:
            # Execute the function
            result = action.executor_fn(**action.params)
            self.handle_completion(action, result)
            return result
        except Exception as e:
            error_msg = str(e)
            self.handle_failure(action, error_msg)
            raise ExecutionError(f"Action execution failed: {error_msg}")

    def handle_completion(self, action: Action, result: Any) -> None:
        """Handle action completion

        Args:
            action: Completed action
            result: Execution result
        """
        action.complete(result)
        self._log_action_completion(action)

    def handle_failure(self, action: Action, error: str) -> None:
        """Handle action failure

        Args:
            action: Failed action
            error: Error message
        """
        action.fail(error)
        self._log_action_failure(action)

    def retry_action(self, action: Action) -> None:
        """Retry a failed action

        Args:
            action: Action to retry

        Raises:
            ActionError: If max retries exceeded
        """
        if action.state != ActionState.FAILED:
            raise ActionError(f"Cannot retry action in {action.state} state")

        if action.retry_count >= self.max_retries:
            raise ActionError(
                f"Max retries ({self.max_retries}) exceeded for action {action.id}"
            )

        action.retry()

    def _log_action_start(self, action: Action) -> None:
        """Log action start (write-ahead logging)"""
        self._execution_log[f"{action.id}:start"] = action

    def _log_action_completion(self, action: Action) -> None:
        """Log action completion"""
        self._execution_log[f"{action.id}:complete"] = action

    def _log_action_failure(self, action: Action) -> None:
        """Log action failure"""
        self._execution_log[f"{action.id}:fail"] = action

    def get_execution_log(self) -> Dict[str, Action]:
        """Get execution log for durability verification"""
        return self._execution_log.copy()

    def get_stats(self) -> Dict:
        """Get executor statistics"""
        completed = sum(
            1 for v in self._execution_log.values() if v.state == ActionState.COMPLETED
        )
        failed = sum(
            1 for v in self._execution_log.values() if v.state == ActionState.FAILED
        )

        return {
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "total_executed": len(self._execution_log),
            "completed": completed,
            "failed": failed,
        }
