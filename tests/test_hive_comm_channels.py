from __future__ import annotations

import asyncio
from pathlib import Path


class _EventsStub:
    def __init__(self) -> None:
        self.emitted = []

    def emit(self, event_type: str, payload: dict, **kwargs) -> None:
        self.emitted.append((event_type, payload, kwargs))

    def subscribe(self, _event_type: str, _handler) -> None:
        return None


class _HubStub:
    def __init__(self) -> None:
        self.events = _EventsStub()
        self.config = None


def test_hive_envelope_preserves_ack_fields(tmp_path: Path):
    from core.module_hive_runtime import RedundantMessenger

    hub = _HubStub()
    messenger = RedundantMessenger(
        hub,
        "demo",
        channels=["event_bus", "outbox", "nats"],
        outbox_root=tmp_path / "hives" / "demo",
    )

    async def _run():
        msg_id = await messenger.send(
            "hive.heartbeat",
            {"health": {"ok": True}},
            require_ack=True,
            retries=0,
        )
        return msg_id

    msg_id = asyncio.run(_run())
    assert msg_id
    assert hub.events.emitted
    _, payload, _meta = hub.events.emitted[-1]
    assert payload["message_id"] == msg_id
    assert payload["module_id"] == "demo"
    assert payload["event_type"] == "hive.heartbeat"
    assert payload["require_ack"] is True
    assert isinstance(payload.get("sequence"), int)

    outbox_dir = tmp_path / "hives" / "demo" / "outbox"
    assert outbox_dir.exists()
    assert any(p.name.endswith(f"_{msg_id}.json") for p in outbox_dir.glob("*.json"))


def test_hive_nats_channel_is_optional(tmp_path: Path):
    from core.module_hive_runtime import RedundantMessenger

    hub = _HubStub()
    messenger = RedundantMessenger(
        hub,
        "demo",
        channels=["nats", "outbox"],
        outbox_root=tmp_path / "hives" / "demo",
    )

    async def _run():
        # Should not raise even if nats-py is missing.
        return await messenger.send("hive.test", {"x": 1}, require_ack=False, retries=0)

    msg_id = asyncio.run(_run())
    assert msg_id
