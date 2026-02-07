from __future__ import annotations

import os
from pathlib import Path


class _Hub:
    def __init__(self):
        self.config = type("C", (), {"instance_id": "primary"})()


def test_module_registry_persists_seen_message_ids(tmp_path: Path, monkeypatch):
    from core.module_registry import ModuleRegistry

    monkeypatch.setenv("AAS_HIVE_DEDUPE_PERSIST", "true")
    monkeypatch.setenv("AAS_HIVE_DEDUPE_PERSIST_INTERVAL_SEC", "0")
    monkeypatch.setenv("AAS_HIVE_DEDUPE_TTL", "3600")
    monkeypatch.setenv("AAS_HIVE_DEDUPE_MAX", "100")

    state_path = tmp_path / "dedupe.json"

    # Avoid scanning the full repo for module manifests in this unit test.
    monkeypatch.setattr(ModuleRegistry, "_load_manifests", lambda self: None)

    hub = _Hub()
    reg1 = ModuleRegistry(hub, workspace_root=tmp_path, dedupe_state_path=state_path)
    assert reg1._note_message_seen("mid-1") is False
    assert state_path.exists()

    reg2 = ModuleRegistry(hub, workspace_root=tmp_path, dedupe_state_path=state_path)
    assert reg2._note_message_seen("mid-1") is True


def test_module_registry_persists_last_sequences(tmp_path: Path, monkeypatch):
    from core.module_registry import ModuleRegistry

    monkeypatch.setenv("AAS_HIVE_DEDUPE_PERSIST", "true")
    monkeypatch.setenv("AAS_HIVE_DEDUPE_PERSIST_INTERVAL_SEC", "0")
    monkeypatch.setenv("AAS_HIVE_DEDUPE_TTL", "3600")
    monkeypatch.setenv("AAS_HIVE_DEDUPE_MAX", "100")

    state_path = tmp_path / "dedupe.json"

    monkeypatch.setattr(ModuleRegistry, "_load_manifests", lambda self: None)

    hub = _Hub()
    reg1 = ModuleRegistry(hub, workspace_root=tmp_path, dedupe_state_path=state_path)
    assert reg1._note_message_seen("mid-a", module_id="maelstrom", sequence=5) is False

    reg2 = ModuleRegistry(hub, workspace_root=tmp_path, dedupe_state_path=state_path)
    # Lower sequence should be treated as duplicate based on persisted last_seq.
    assert reg2._note_message_seen("mid-b", module_id="maelstrom", sequence=4) is True
