from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.runtime_service_toggles import RuntimeServiceToggles


def test_runtime_service_toggles_persist_and_reload(tmp_path: Path) -> None:
    state_file = tmp_path / "artifacts" / "runtime_services.json"
    toggles = RuntimeServiceToggles(
        state_file,
        defaults={
            "batch_auto_monitor": True,
            "github_loop": True,
            "ws_broadcaster": True,
            "maintenance_loop": True,
        },
    )

    assert toggles.is_enabled("github_loop") is True
    changed = toggles.set_enabled("github_loop", False)
    assert changed is True
    assert toggles.is_enabled("github_loop") is False

    loaded = RuntimeServiceToggles(
        state_file,
        defaults={
            "batch_auto_monitor": True,
            "github_loop": True,
            "ws_broadcaster": True,
            "maintenance_loop": True,
        },
    )
    assert loaded.is_enabled("github_loop") is False

    payload = json.loads(state_file.read_text(encoding="utf-8"))
    assert payload["services"]["github_loop"] is False


def test_runtime_service_toggles_unknown_key_raises(tmp_path: Path) -> None:
    toggles = RuntimeServiceToggles(
        tmp_path / "state.json",
        defaults={"batch_auto_monitor": True},
    )

    with pytest.raises(KeyError):
        toggles.is_enabled("unknown")

    with pytest.raises(KeyError):
        toggles.set_enabled("unknown", True)
