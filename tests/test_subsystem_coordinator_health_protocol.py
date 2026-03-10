"""Health protocol tests for SubsystemCoordinator."""

import pytest
from unittest.mock import Mock

from core.subsystem_interfaces import (
    SubsystemCoordinator,
    DecisionEngine,
    ModelManager,
    GameOrchestrator,
)
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_subsystem_coordinator_get_status():
    coordinator = SubsystemCoordinator()
    status = coordinator.get_status()
    assert status["type"] == "SubsystemCoordinator"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status
    assert status["metrics"]["registered_components"] == 0
    assert status["metrics"]["fully_configured"] is False


def test_subsystem_coordinator_health_check():
    coordinator = SubsystemCoordinator()
    result = coordinator.health_check()
    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["coordinator_operational"] is True
    assert result.checks["lifecycle_running"] is True


def test_subsystem_coordinator_lifecycle_state():
    coordinator = SubsystemCoordinator()
    assert coordinator.lifecycle_state == LifecycleState.RUNNING


def test_subsystem_coordinator_with_components_get_status():
    coordinator = SubsystemCoordinator(
        decision_engine=Mock(spec=DecisionEngine),
        model_manager=Mock(spec=ModelManager),
        game_orchestrator=Mock(spec=GameOrchestrator),
    )
    status = coordinator.get_status()
    assert status["metrics"]["registered_components"] == 3
    assert status["metrics"]["fully_configured"] is True
