"""
Test DatabaseManager adoption of Wave 2 health protocol.
"""
import pytest
from pathlib import Path
from core.db_manager import DatabaseManager
from core.manager_health_protocol import HealthStatus, LifecycleState
import tempfile


def test_database_manager_status_has_protocol_and_legacy_fields(tmp_path):
    """DatabaseManager.get_status() should return both protocol and legacy fields."""
    db_path = tmp_path / "test.db"
    manager = DatabaseManager(db_path=str(db_path))
    manager.create_tables()
    
    status = manager.get_status()
    
    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "DatabaseManager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
    assert "health_status" in status
    assert status["health_status"] in [e.value for e in HealthStatus]
    
    # Legacy fields
    assert "type" in status
    assert status["type"] == "DatabaseManager"
    assert "version" in status
    assert "db_path" in status
    assert "db_exists" in status
    assert "table_count" in status
    assert isinstance(status["table_count"], int)


def test_database_manager_health_check_reports_healthy(tmp_path):
    """DatabaseManager.health_check() should report healthy when database is operational."""
    db_path = tmp_path / "test.db"
    manager = DatabaseManager(db_path=str(db_path))
    manager.create_tables()
    
    health = manager.health_check()
    
    assert health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED]
    assert "db_exists" in health.checks
    assert "engine_alive" in health.checks
    assert "can_connect" in health.checks
    assert health.checks["engine_alive"] is True


def test_database_manager_lifecycle_state_progression(tmp_path):
    """DatabaseManager should transition through lifecycle states correctly."""
    db_path = tmp_path / "test.db"
    manager = DatabaseManager(db_path=str(db_path))
    
    # Should be RUNNING after initialization
    assert manager.get_lifecycle_state() == LifecycleState.RUNNING
    
    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
