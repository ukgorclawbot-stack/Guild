"""Health protocol tests for MeshCoordinator."""

import pytest
from unittest.mock import MagicMock

from core.hive_core import MeshCoordinator
from core.manager_health_protocol import HealthStatus, LifecycleState


@pytest.fixture
def mesh_coordinator():
    mock_hive = MagicMock()
    return MeshCoordinator(hive_core=mock_hive)


def test_mesh_coordinator_get_status(mesh_coordinator):
    status = mesh_coordinator.get_status()
    assert status["type"] == "MeshCoordinator"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status
    assert status["metrics"]["topology_nodes"] == 0
    assert status["metrics"]["routing_table_entries"] == 0
    assert status["metrics"]["optimization_history_count"] == 0


def test_mesh_coordinator_health_check(mesh_coordinator):
    result = mesh_coordinator.health_check()
    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["hive_core_connected"] is True
    assert result.checks["mesh_topology_accessible"] is True
    assert result.checks["routing_table_accessible"] is True


def test_mesh_coordinator_lifecycle_state(mesh_coordinator):
    assert mesh_coordinator.lifecycle_state == LifecycleState.RUNNING
