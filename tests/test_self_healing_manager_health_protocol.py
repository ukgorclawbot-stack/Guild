"""Health protocol tests for SelfHealingManager."""

import pytest
from unittest.mock import MagicMock

from core.manager_health_protocol import HealthStatus, LifecycleState


@pytest.fixture
def manager(tmp_path):
    """Fixture providing a SelfHealingManager with mocked dependencies."""
    import core.db_manager as dbm

    dbm._db_manager = None  # type: ignore
    db = dbm.DatabaseManager(db_path=str(tmp_path / "test.db"), echo=False)
    db.create_tables()

    from core.config import load_config
    from core.self_healing_manager import SelfHealingManager

    config = load_config()
    workspace = MagicMock()
    knowledge = MagicMock()
    return SelfHealingManager(config=config, workspace=workspace, knowledge=knowledge, db=db)


def test_self_healing_manager_get_status(manager):
    status = manager.get_status()
    assert status["type"] == "SelfHealingManager"
    assert status["version"] == "1.0.0"
    assert "lifecycle_state" in status
    assert "health_status" in status
    assert status["metrics"]["workspace_available"] is True
    assert status["metrics"]["knowledge_available"] is True
    assert status["metrics"]["error_signatures"] == 0


def test_self_healing_manager_health_check(manager):
    result = manager.health_check()
    assert result.is_healthy is True
    assert result.status == HealthStatus.HEALTHY
    assert result.checks["workspace_accessible"] is True
    assert result.checks["knowledge_accessible"] is True
    assert result.checks["error_registry_accessible"] is True


def test_self_healing_manager_lifecycle_state(manager):
    assert manager.lifecycle_state == LifecycleState.RUNNING
