"""
Test suite for AgentCollaborationManager health protocol compliance.
Validates protocol adoption and backward compatibility.
Uses an in-memory SQLite DB to avoid external dependencies.
"""

import pytest
from unittest.mock import MagicMock, patch
from core.collaboration_manager import AgentCollaborationManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def _make_manager():
    """Create a manager with a mocked DB."""
    db = MagicMock()
    # Mock get_session as a context manager
    session_mock = MagicMock()
    db.get_session.return_value.__enter__ = MagicMock(return_value=session_mock)
    db.get_session.return_value.__exit__ = MagicMock(return_value=False)
    # Mock active agents query to return empty list
    session_mock.query.return_value.filter_by.return_value.all.return_value = []
    return AgentCollaborationManager(db=db)


def test_collaboration_manager_protocol_compliance():
    """Verify AgentCollaborationManager returns protocol-compliant status payload."""
    manager = _make_manager()
    status = manager.get_status()

    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "agent_collaboration_manager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] in [s.value for s in LifecycleState]
    assert "health_status" in status
    assert status["health_status"] in [h.value for h in HealthStatus]
    assert "metrics" in status
    assert isinstance(status["metrics"], dict)

    # Legacy backward-compatibility fields
    assert "type" in status
    assert status["type"] == "AgentCollaborationManager"
    assert "version" in status
    assert "active_agents" in status
    assert "agent_profiles" in status


def test_collaboration_manager_health_check():
    """Verify health_check returns proper HealthCheckResult structure."""
    manager = _make_manager()
    result = manager.health_check()

    assert result.status in [h for h in HealthStatus]
    assert isinstance(result.is_healthy, bool)
    assert isinstance(result.checks, dict)
    assert isinstance(result.message, str)

    # Expected check keys
    assert "database_connected" in result.checks
    assert "agent_profiles_loaded" in result.checks
    assert "active_agents_queryable" in result.checks


def test_collaboration_manager_lifecycle_progression():
    """Verify lifecycle state transitions to RUNNING after init."""
    manager = _make_manager()

    assert manager.lifecycle_state == LifecycleState.RUNNING

    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
