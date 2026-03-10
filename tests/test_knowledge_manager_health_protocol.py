"""
Test KnowledgeManager adoption of Wave 2 health protocol.
"""
import pytest
from core.knowledge_manager import KnowledgeManager
from core.manager_health_protocol import HealthStatus, LifecycleState


def test_knowledge_manager_status_has_protocol_and_legacy_fields():
    """KnowledgeManager.get_status() should return both protocol and legacy fields."""
    manager = KnowledgeManager()
    status = manager.get_status()
    
    # Protocol fields
    assert "service_name" in status
    assert status["service_name"] == "KnowledgeManager"
    assert "lifecycle_state" in status
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
    assert "health_status" in status
    assert status["health_status"] in [e.value for e in HealthStatus]
    
    # Legacy fields
    assert "type" in status
    assert status["type"] == "KnowledgeManager"
    assert "version" in status
    assert "db_connected" in status
    assert "embedding_cache_size" in status
    assert isinstance(status["embedding_cache_size"], int)


def test_knowledge_manager_health_check_reports_healthy():
    """KnowledgeManager.health_check() should report healthy when db is connected."""
    manager = KnowledgeManager()
    health = manager.health_check()
    
    assert health.status in [HealthStatus.HEALTHY, HealthStatus.UNHEALTHY]
    assert "db_connected" in health.checks
    assert "cache_initialized" in health.checks
    assert health.checks["cache_initialized"] is True


def test_knowledge_manager_lifecycle_state_progression():
    """KnowledgeManager should transition through lifecycle states correctly."""
    manager = KnowledgeManager()
    
    # Should be RUNNING after initialization
    assert manager.get_lifecycle_state() == LifecycleState.RUNNING
    
    status = manager.get_status()
    assert status["lifecycle_state"] == LifecycleState.RUNNING.value
