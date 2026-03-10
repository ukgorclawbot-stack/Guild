"""Health protocol tests for OptimizationMigrationManager (batch E)."""

from core.optimization.migration_manager import OptimizationMigrationManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_optimization_migration_manager_get_status() -> None:
    mgr = OptimizationMigrationManager()
    status = mgr.get_status()

    assert status["type"] == "OptimizationMigrationManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_optimization_migration_manager_health_check() -> None:
    mgr = OptimizationMigrationManager()
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["backup_dir_configured"] is True


def test_optimization_migration_manager_lifecycle_state() -> None:
    mgr = OptimizationMigrationManager()
    assert mgr.lifecycle_state == LifecycleState.RUNNING
