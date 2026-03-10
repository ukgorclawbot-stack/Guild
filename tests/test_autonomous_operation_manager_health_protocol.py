"""
Test suite for AutonomousOperationManager health protocol compliance.
Uses sys.modules stubbing to avoid requiring the full Hydra/Hive stack.
"""

import sys
import types
from unittest.mock import MagicMock
import pytest


def _stub_heavy_deps():
    """Stub out modules with heavy external dependencies before import."""
    stubs = [
        "guild",
        "guild.core",
        "core.guild_hydra_integration",
        "core.hive_evolution",
        "core.hydra_problem_solver",
    ]
    for mod in stubs:
        if mod not in sys.modules:
            sys.modules[mod] = MagicMock()

    # Provide typed stubs so class references resolve
    ghi = sys.modules["core.guild_hydra_integration"]
    ghi.GuildHydraIntegrator = type("GuildHydraIntegrator", (), {})

    he = sys.modules["core.hive_evolution"]
    he.DistributedHiveCore = type("DistributedHiveCore", (), {})

    hps = sys.modules["core.hydra_problem_solver"]
    hps.HydraProblemSolver = type("HydraProblemSolver", (), {})


_stub_heavy_deps()

from core.autonomous_operation_manager import (  # noqa: E402
    AutonomousOperationManager,
    AutonomousOperationLevel,
    SystemHealthStatus,
)
from core.manager_health_protocol import HealthStatus, LifecycleState  # noqa: E402


def _make_manager():
    """Create AutonomousOperationManager with mocked heavy dependencies."""
    manager = AutonomousOperationManager(
        guild_hydra_integrator=MagicMock(),
        hive_core=MagicMock(),
        hydra_solver=MagicMock(),
    )
    return manager


def test_autonomous_operation_manager_protocol_compliance():
    """Verify AutonomousOperationManager returns protocol-compliant status payload."""
    manager = _make_manager()
    status = manager.get_status()

    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "autonomous_operation_manager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] in [s.value for s in LifecycleState]
    assert "health_status" in status
    assert status["health_status"] in [h.value for h in HealthStatus]
    assert "metrics" in status
    assert isinstance(status["metrics"], dict)

    # Legacy fields
    assert "type" in status
    assert status["type"] == "AutonomousOperationManager"
    assert "version" in status
    assert "operation_level" in status
    assert "system_health" in status
    assert "autonomous_actions_taken" in status


def test_autonomous_operation_manager_health_check():
    """Verify health_check returns proper HealthCheckResult structure."""
    manager = _make_manager()
    result = manager.health_check()

    assert result.status in [h for h in HealthStatus]
    assert isinstance(result.is_healthy, bool)
    assert isinstance(result.checks, dict)
    assert isinstance(result.message, str)

    assert "operation_level_set" in result.checks
    assert "predictive_analytics_ready" in result.checks
    assert "self_optimization_ready" in result.checks
    assert "agent_evolution_ready" in result.checks


def test_autonomous_operation_manager_lifecycle_progression():
    """Verify lifecycle state transitions to RUNNING after init."""
    manager = _make_manager()

    assert manager.lifecycle_state == LifecycleState.RUNNING

    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value

