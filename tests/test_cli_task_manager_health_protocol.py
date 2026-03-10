"""Health protocol tests for CLITaskManager (Wave 2, cycle 16)."""
import pytest

from core.cli_task_manager import CLITaskManager, TaskStatus
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_cli_task_manager_get_status():
    """CLITaskManager.get_status() returns a well-formed protocol payload."""
    mgr = CLITaskManager()
    status = mgr.get_status()

    assert status["type"] == "CLITaskManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_cli_task_manager_health_check():
    """CLITaskManager.health_check() returns HEALTHY when no failed tasks."""
    mgr = CLITaskManager()
    mgr.create_task("t1", "Task One", "A simple task")
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert "task_registry_accessible" in result.checks
    assert result.checks["task_registry_accessible"] is True
    assert "CLITaskManager" in result.message


def test_cli_task_manager_lifecycle_state():
    """CLITaskManager reaches RUNNING lifecycle state after init."""
    mgr = CLITaskManager()

    assert mgr.lifecycle_state == LifecycleState.RUNNING
