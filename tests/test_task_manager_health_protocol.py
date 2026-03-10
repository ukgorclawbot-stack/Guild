from types import SimpleNamespace
from pathlib import Path

from core.task_manager import TaskManager
from core.manager_health_protocol import LifecycleState, HealthStatus


def _build_stub_manager(tmp_path: Path, *, total_tasks: int = 3, db_ok: bool = True, worker_ok: bool = True):
    tm = TaskManager.__new__(TaskManager)
    tm._lifecycle_state = LifecycleState.RUNNING
    tm._state_lock = False
    tm._state_history = []
    tm._state_callbacks = []
    tm.config = SimpleNamespace(linear_api_key=None)
    tm.db = SimpleNamespace(engine=object() if db_ok else None)
    tm.worker = SimpleNamespace(is_running=worker_ok)
    tm.board_path = tmp_path / "ACTIVE_TASKS.md"
    tm.board_path.write_text("# board", encoding="utf-8")
    tm.get_health_summary = lambda: {"summary": {"total_tasks": total_tasks, "health_score": "Good"}}
    return tm


def test_task_manager_status_legacy_and_protocol_fields(tmp_path):
    manager = _build_stub_manager(tmp_path, total_tasks=5, db_ok=True, worker_ok=True)

    status = manager.get_status()

    # protocol fields
    assert status["service_name"] == "TaskManager"
    assert status["lifecycle_state"] == "running"
    assert status["health_status"] == "healthy"
    assert status["metrics"]["total_tasks"] == 5

    # legacy fields
    assert status["type"] == "TaskManager"
    assert status["version"] == "2.0"
    assert status["total_tasks"] == 5
    assert status["db_connected"] is True


def test_task_manager_health_check_reports_degraded_when_worker_down(tmp_path):
    manager = _build_stub_manager(tmp_path, total_tasks=2, db_ok=True, worker_ok=False)

    health = manager.health_check()

    assert health.status == HealthStatus.DEGRADED
    assert health.is_healthy is False
    assert health.checks["db_connected"] is True
    assert health.checks["worker_running"] is False
