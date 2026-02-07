from __future__ import annotations

import asyncio
from pathlib import Path


class _EventsStub:
    def emit(self, *_args, **_kwargs) -> None:
        return None


class _HubStub:
    def __init__(self) -> None:
        self.events = _EventsStub()
        self.config = type("C", (), {"instance_id": "primary"})()


class _NatsStub:
    def __init__(self) -> None:
        self.published = []
        self.can_publish = True

    async def try_publish(
        self, module_id: str, event_type: str, envelope: dict
    ) -> bool:
        if not self.can_publish:
            return False
        self.published.append((module_id, event_type, envelope))
        return True

    async def publish(self, module_id: str, event_type: str, envelope: dict) -> None:
        await self.try_publish(module_id, event_type, envelope)


def test_outbox_replay_skips_acked_messages(tmp_path: Path):
    from core.module_hive_runtime import RedundantMessenger

    hub = _HubStub()
    nats = _NatsStub()
    nats.can_publish = False
    messenger = RedundantMessenger(
        hub,
        "demo",
        channels=["outbox", "nats"],
        outbox_root=tmp_path / "hives" / "demo",
        nats_publisher=nats,  # type: ignore[arg-type]
    )

    async def run_send() -> tuple[str, int]:
        msg_id = await messenger.send(
            "hive.verify.result",
            {"ok": True},
            require_ack=True,
            retries=0,
        )
        meta = messenger.pending_acks.get(msg_id)
        assert meta
        return msg_id, int(meta["sequence"])

    msg_id, seq = asyncio.run(run_send())
    assert msg_id

    # Ack it (as if delivered) and ensure cursor advances.
    messenger.record_ack(msg_id, sequence=seq)
    assert getattr(messenger, "_acked_cursor_sequence", 0) >= seq

    nats.can_publish = True
    published = asyncio.run(messenger.replay_outbox_to_nats_once(max_messages=10))
    assert published == 0
    assert nats.published == []


def test_outbox_replay_republishes_unacked_even_if_nats_cursor_advanced(tmp_path: Path):
    from core.module_hive_runtime import RedundantMessenger

    hub = _HubStub()
    nats = _NatsStub()
    nats.can_publish = False
    messenger = RedundantMessenger(
        hub,
        "demo",
        channels=["outbox", "nats"],
        outbox_root=tmp_path / "hives" / "demo",
        nats_publisher=nats,  # type: ignore[arg-type]
    )

    async def run_send() -> tuple[str, int]:
        msg_id = await messenger.send(
            "hive.verify.result",
            {"ok": True},
            require_ack=True,
            retries=0,
        )
        meta = messenger.pending_acks.get(msg_id)
        assert meta
        return msg_id, int(meta["sequence"])

    msg_id, seq = asyncio.run(run_send())
    assert msg_id
    messenger.pending_acks.clear()
    # Simulate a publish-based cursor that advanced past the message.
    messenger._nats_cursor_sequence = seq

    nats.can_publish = True
    published = asyncio.run(messenger.replay_outbox_to_nats_once(max_messages=10))
    assert published == 1
    assert len(nats.published) == 1
