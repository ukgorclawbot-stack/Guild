"""
Test suite for ChimeraManager health protocol compliance.
Validates protocol adoption and backward compatibility.
"""

import pytest
from pathlib import Path
from core.chimera_manager import ChimeraManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_chimera_manager_protocol_compliance():
    """Verify ChimeraManager returns protocol-compliant status payload."""
    manager = ChimeraManager()
    status = manager.get_status()

    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "chimera_manager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] in [s.value for s in LifecycleState]
    assert "health_status" in status
    assert status["health_status"] in [h.value for h in HealthStatus]
    assert "metrics" in status
    assert isinstance(status["metrics"], dict)

    # Legacy backward compatibility fields
    assert "type" in status
    assert status["type"] == "ChimeraManager"
    assert "version" in status
    assert "chimera_count" in status
    assert "plugin_directory" in status
    assert "registry_path" in status


def test_chimera_manager_health_check():
    """Verify health_check returns proper HealthCheckResult structure."""
    manager = ChimeraManager()
    result = manager.health_check()

    assert result.service_name == "chimera_manager"
    assert result.status in [h for h in HealthStatus]
    assert isinstance(result.checks, dict)
    assert isinstance(result.details, dict)
    assert isinstance(result.message, str)

    # Expected checks
    assert "plugin_directory_exists" in result.checks
    assert "registry_exists" in result.checks
    assert "chimera_plugins_available" in result.checks


def test_chimera_manager_lifecycle_progression():
    """Verify lifecycle state transitions properly."""
    manager = ChimeraManager()

    # Should be in RUNNING state after initialization
    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value

    # Verify lifecycle_state is tracked
    assert manager.lifecycle_state == LifecycleState.RUNNING
