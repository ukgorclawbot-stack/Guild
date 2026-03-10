"""
Test MerlinManager adoption of Wave 2 health protocol.
"""
import pytest
from pathlib import Path
from core.merlin_manager import MerlinManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_merlin_manager_status_has_protocol_and_legacy_fields(tmp_path, monkeypatch):
    """MerlinManager.get_status() should return both protocol and legacy fields."""
    monkeypatch.chdir(tmp_path)
    manager = MerlinManager(workspace_root=tmp_path)
    status = manager.get_status()
    
    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "MerlinManager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
    assert "health_status" in status
    assert status["health_status"] in [e.value for e in HealthStatus]
    
    # Legacy fields
    assert "type" in status
    assert status["type"] == "MerlinManager"
    assert "version" in status
    assert "merlin_root" in status
    assert "launcher" in status
    assert "health_url" in status
    assert "process_alive" in status
    assert isinstance(status["process_alive"], bool)


def test_merlin_manager_health_check_reports_degraded_when_not_running(tmp_path, monkeypatch):
    """MerlinManager.health_check() should report degraded when Merlin is not running."""
    monkeypatch.chdir(tmp_path)
    manager = MerlinManager(workspace_root=tmp_path)
    health = manager.health_check()
    
    # Should be degraded or unhealthy when not running
    assert health.status in [HealthStatus.DEGRADED, HealthStatus.UNHEALTHY]
    assert "process_alive" in health.checks
    assert health.checks["process_alive"] is False


def test_merlin_manager_lifecycle_state_progression(tmp_path, monkeypatch):
    """MerlinManager should transition through lifecycle states correctly."""
    monkeypatch.chdir(tmp_path)
    manager = MerlinManager(workspace_root=tmp_path)
    
    # Should be RUNNING after initialization
    assert manager.get_lifecycle_state() == LifecycleState.RUNNING
    
    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
