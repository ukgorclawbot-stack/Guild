from __future__ import annotations

import asyncio
from pathlib import Path


class _EventsStub:
    def emit(self, *_args, **_kwargs) -> None:
        return None


class _HubStub:
    def __init__(self) -> None:
        self.events = _EventsStub()
        self.config = None


class _NatsStub:
    def __init__(self) -> None:
        self.can_publish = False
        self.published = []

    async def try_publish(
        self, module_id: str, event_type: str, envelope: dict
    ) -> bool:
        if not self.can_publish:
            return False
        self.published.append((module_id, event_type, envelope))
        return True

    async def publish(self, module_id: str, event_type: str, envelope: dict) -> None:
        await self.try_publish(module_id, event_type, envelope)


def test_outbox_replay_publishes_after_nats_recovers(tmp_path: Path):
    from core.module_hive_runtime import RedundantMessenger

    hub = _HubStub()
    nats = _NatsStub()

    messenger = RedundantMessenger(
        hub,
        "demo",
        channels=["outbox", "nats"],
        outbox_root=tmp_path / "hives" / "demo",
        nats_publisher=nats,  # type: ignore[arg-type]
    )

    async def _run() -> str:
        return await messenger.send(
            "hive.verify.result",
            {"ok": True},
            require_ack=False,
            retries=0,
        )

    msg_id = asyncio.run(_run())
    assert msg_id
    assert nats.published == []

    nats.can_publish = True
    published = asyncio.run(messenger.replay_outbox_to_nats_once(max_messages=10))
    assert published == 1
    assert len(nats.published) == 1

    published2 = asyncio.run(messenger.replay_outbox_to_nats_once(max_messages=10))
    assert published2 == 0
