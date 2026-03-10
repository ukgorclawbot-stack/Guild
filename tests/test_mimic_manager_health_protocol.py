"""
Test suite for MimicManager health protocol compliance.
Validates protocol adoption and backward compatibility.
"""

import pytest
from core.mimic_manager import MimicManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_mimic_manager_protocol_compliance():
    """Verify MimicManager returns protocol-compliant status payload."""
    manager = MimicManager()
    status = manager.get_status()

    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "mimic_manager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] in [s.value for s in LifecycleState]
    assert "health_status" in status
    assert status["health_status"] in [h.value for h in HealthStatus]
    assert "metrics" in status
    assert isinstance(status["metrics"], dict)

    # Legacy backward compatibility fields
    assert "type" in status
    assert status["type"] == "MimicManager"
    assert "version" in status
    assert "mimic_count" in status
    assert "plugin_directory" in status


def test_mimic_manager_health_check():
    """Verify health_check returns proper HealthCheckResult structure."""
    manager = MimicManager()
    result = manager.health_check()

    assert result.status in [h for h in HealthStatus]
    assert isinstance(result.is_healthy, bool)
    assert isinstance(result.checks, dict)
    assert isinstance(result.message, str)

    # Expected checks
    assert "plugin_directory_exists" in result.checks
    assert "has_mimicked_plugins" in result.checks
    assert "registry_accessible" in result.checks


def test_mimic_manager_lifecycle_progression():
    """Verify lifecycle state transitions to RUNNING after init."""
    manager = MimicManager()

    assert manager.lifecycle_state == LifecycleState.RUNNING

    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
