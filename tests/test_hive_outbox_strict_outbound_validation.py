from __future__ import annotations

import os
from pathlib import Path


class _EventsStub:
    def emit(self, *_args, **_kwargs) -> None:
        return None


class _HubStub:
    def __init__(self) -> None:
        self.events = _EventsStub()
        self.config = type("C", (), {"instance_id": "primary"})()


def test_outbox_blocks_invalid_envelope_when_strict(tmp_path: Path, monkeypatch):
    from core.module_hive_runtime import RedundantMessenger

    monkeypatch.setenv("AAS_COMM_VALIDATE_OUTBOUND", "true")

    hub = _HubStub()
    messenger = RedundantMessenger(
        hub,
        "demo",
        channels=["outbox"],
        outbox_root=tmp_path / "hives" / "demo",
    )

    # Missing required fields for HiveCommEnvelope.
    bad = {"schemaName": "HiveCommEnvelope", "schemaVersion": "1.0.0"}
    messenger._record_outbox(bad)

    assert not list(messenger.outbox_dir.glob("*.json"))
    assert messenger._outbox_index == {}
