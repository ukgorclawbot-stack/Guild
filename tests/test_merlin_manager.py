from __future__ import annotations

import os
import signal
from pathlib import Path

import pytest

from core.merlin_manager import MerlinManager


def _build_manager(tmp_path: Path) -> MerlinManager:
    manager = MerlinManager(workspace_root=tmp_path)
    manager.launcher.parent.mkdir(parents=True, exist_ok=True)
    manager.launcher.write_text("# launcher placeholder\n", encoding="utf-8")
    manager.pid_file = tmp_path / "artifacts" / "merlin.pid"
    manager.runtime_file = tmp_path / "artifacts" / "merlin_runtime.json"
    manager.log_file = tmp_path / "artifacts" / "merlin.log"
    manager.health_url = "http://127.0.0.1:8000/health"
    return manager


def test_status_uses_health_when_pid_missing(tmp_path, monkeypatch) -> None:
    manager = _build_manager(tmp_path)
    monkeypatch.setattr(manager, "_read_pid", lambda: None)
    monkeypatch.setattr(manager, "_health_check", lambda timeout_s=1.5: (True, 200, None))

    status = manager.status()

    assert status["running"] is True
    assert status["runtime_source"] == "health"
    assert status["pid"] is None
    assert status["health_ok"] is True
    assert status["health_status"] == 200


def test_start_short_circuits_when_health_is_already_up(tmp_path, monkeypatch) -> None:
    manager = _build_manager(tmp_path)
    monkeypatch.setattr(manager, "_read_pid", lambda: None)
    monkeypatch.setattr(manager, "_health_check", lambda timeout_s=1.5: (True, 200, None))

    def _unexpected_popen(*args, **kwargs):  # pragma: no cover - guard path
        raise AssertionError("start() should not spawn launcher when health is already up")

    monkeypatch.setattr("core.merlin_manager.subprocess.Popen", _unexpected_popen)

    result = manager.start()

    assert result["ok"] is True
    assert result["status"] == "already_running"
    assert result["runtime_source"] == "health"


def test_start_early_exit_with_healthy_external_runtime(tmp_path, monkeypatch) -> None:
    manager = _build_manager(tmp_path)
    monkeypatch.setattr(manager, "_read_pid", lambda: None)

    checks = iter(
        [
            (False, None, "connection_refused"),  # status() probe before spawn
            (True, 200, None),  # probe after launcher exits
        ]
    )
    monkeypatch.setattr(manager, "_health_check", lambda timeout_s=1.5: next(checks))
    monkeypatch.setattr("core.merlin_manager.time.sleep", lambda *_args, **_kwargs: None)

    class _ExitedProc:
        pid = 43210

        @staticmethod
        def poll() -> int:
            return 1

    monkeypatch.setattr("core.merlin_manager.subprocess.Popen", lambda *args, **kwargs: _ExitedProc())

    result = manager.start()

    assert result["ok"] is True
    assert result["status"] == "already_running_external"
    assert result["runtime_source"] == "health"
    assert not manager.pid_file.exists()


def test_stop_reports_external_unmanaged_when_no_pid(tmp_path, monkeypatch) -> None:
    manager = _build_manager(tmp_path)
    monkeypatch.setattr(manager, "_read_pid", lambda: None)
    monkeypatch.setattr(manager, "_health_check", lambda timeout_s=1.5: (True, 200, None))

    result = manager.stop()

    assert result["ok"] is False
    assert result["status"] == "external_running_unmanaged"
    assert result["health_status"] == 200


def test_stop_uses_process_group_signal_on_posix(tmp_path, monkeypatch) -> None:
    if os.name == "nt":
        pytest.skip("Process-group signaling is POSIX-specific")

    manager = _build_manager(tmp_path)
    monkeypatch.setattr(manager, "_read_pid", lambda: 24680)
    alive_checks = iter([True, False])
    monkeypatch.setattr(manager, "_pid_alive", lambda _pid: next(alive_checks, False))
    monkeypatch.setattr("core.merlin_manager.time.sleep", lambda *_args, **_kwargs: None)

    killpg_calls: list[tuple[int, signal.Signals]] = []

    def _fake_killpg(pid: int, sig: signal.Signals) -> None:
        killpg_calls.append((pid, sig))

    monkeypatch.setattr("core.merlin_manager.os.killpg", _fake_killpg)

    result = manager.stop()

    assert result["ok"] is True
    assert result["status"] == "stopped"
    assert killpg_calls
    assert killpg_calls[0] == (24680, signal.SIGTERM)
