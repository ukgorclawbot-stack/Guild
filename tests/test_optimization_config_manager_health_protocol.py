"""Health protocol tests for OptimizationConfigManager (batch G)."""

from core.optimization.config_manager import OptimizationConfigManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_optimization_config_manager_get_status(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AAS_CONFIG_WATCH_ENABLED", "0")
    cfg = tmp_path / "optimization_test.yaml"
    mgr = OptimizationConfigManager(config_file=str(cfg))
    status = mgr.get_status()

    assert status["type"] == "OptimizationConfigManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status


def test_optimization_config_manager_health_check(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AAS_CONFIG_WATCH_ENABLED", "0")
    cfg = tmp_path / "optimization_test.yaml"
    mgr = OptimizationConfigManager(config_file=str(cfg))
    result = mgr.health_check()

    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["config_loaded"] is True


def test_optimization_config_manager_lifecycle_state(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AAS_CONFIG_WATCH_ENABLED", "0")
    cfg = tmp_path / "optimization_test.yaml"
    mgr = OptimizationConfigManager(config_file=str(cfg))
    assert mgr.lifecycle_state == LifecycleState.RUNNING
