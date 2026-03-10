"""
Test GuildManager adoption of Wave 2 health protocol.
"""
import pytest
from pathlib import Path
from core.guild_manager import GuildManager
from core.manager_health_protocol import HealthStatus, LifecycleState
import shutil


def _build_stub_manager(task_board_exists=True):
    """Build a minimal GuildManager for testing."""
    # Use a unique test path for each test
    test_board_path = "artifacts/test_guild/ACTIVE_TASKS.md"
    
    # Clean up any existing test artifacts
    test_dir = Path("artifacts/test_guild")
    if test_dir.exists():
        shutil.rmtree(test_dir)
    
    if task_board_exists:
        # Create minimal test board
        test_dir.mkdir(parents=True, exist_ok=True)
        Path(test_board_path).write_text(
            "| ID | Priority | Title | Depends On | Status | Assignee | Created | Updated |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| T001 | high | Test Task | - | Queued | - | 2026-03-09 | 2026-03-09 |\n"
        )
    
    manager = GuildManager(task_board_path=test_board_path)
    return manager


def test_guild_manager_status_has_protocol_and_legacy_fields():
    """GuildManager.get_status() should return both protocol and legacy fields."""
    manager = _build_stub_manager(task_board_exists=True)
    status = manager.get_status()
    
    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "GuildManager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
    assert "health_status" in status
    assert status["health_status"] in [e.value for e in HealthStatus]
    
    # Legacy fields
    assert "type" in status
    assert status["type"] == "GuildManager"
    assert "version" in status
    assert "task_board_path" in status
    assert "total_tasks" in status
    assert status["total_tasks"] >= 0


def test_guild_manager_health_check_reports_degraded_when_no_board():
    """GuildManager.health_check() should report unhealthy when board doesn't exist."""
    manager = _build_stub_manager(task_board_exists=False)
    health = manager.health_check()
    
    assert health.status == HealthStatus.UNHEALTHY
    assert health.is_healthy is False
    assert "board_exists" in health.checks
    assert health.checks["board_exists"] is False


def test_guild_manager_health_check_when_board_exists():
    """GuildManager.health_check() should report healthy when board exists with tasks."""
    manager = _build_stub_manager(task_board_exists=True)
    health = manager.health_check()
    
    assert health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED]
    assert "board_exists" in health.checks
    assert health.checks["board_exists"] is True
    assert "has_tasks" in health.checks
