"""Fallback strategies for scheduler plugin."""

from typing import Any, Dict, List, Optional
from datetime import datetime


class FallbackStrategies:
    """Fallback strategies for scheduler."""

    @staticmethod
    def handle_execution_failure(task_id: str) -> Dict[str, Any]:
        """Queue task for retry on execution failure."""
        return {
            "status": "retry_scheduled",
            "task_id": task_id,
            "executed": False,
            "retry_at": datetime.utcnow().isoformat(),
            "attempt": 1,
        }

    @staticmethod
    def handle_schedule_conflict(
        task_id: str, conflicting_tasks: List[str]
    ) -> Dict[str, Any]:
        """Return conflict resolution options."""
        return {
            "status": "conflict",
            "task_id": task_id,
            "conflicting_tasks": conflicting_tasks,
            "resolution_options": ["reschedule", "priority_override", "cancel"],
        }

    @staticmethod
    def handle_missed_deadline(task_id: str, deadline: str) -> Dict[str, Any]:
        """Handle missed deadline scenario."""
        return {
            "status": "deadline_missed",
            "task_id": task_id,
            "original_deadline": deadline,
            "action": "execute_immediately",
            "priority_elevated": True,
        }

    @staticmethod
    def get_default_task_status() -> Dict[str, Any]:
        """Return default task status."""
        return {
            "status": "unknown",
            "scheduled": None,
            "last_run": None,
            "next_run": None,
            "fallback": True,
        }

    @staticmethod
    def handle_dependency_failure(
        task_id: str, unmet_deps: List[str]
    ) -> Dict[str, Any]:
        """Handle unmet dependency failure."""
        return {
            "status": "blocked",
            "task_id": task_id,
            "unmet_dependencies": unmet_deps,
            "action": "waiting_for_dependencies",
        }
