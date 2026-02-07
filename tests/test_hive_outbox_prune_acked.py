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


def test_prune_acked_outbox_removes_only_acked_messages(tmp_path: Path, monkeypatch):
    from core.module_hive_runtime import RedundantMessenger

    monkeypatch.setenv("AAS_HIVE_OUTBOX_PRUNE_ACKED", "true")
    hub = _HubStub()
    messenger = RedundantMessenger(
        hub,
        "demo",
        channels=["outbox"],
        outbox_root=tmp_path / "hives" / "demo",
    )

    async def send_ack() -> tuple[str, int]:
        msg_id = await messenger.send(
            "hive.verify.result",
            {"ok": True},
            require_ack=True,
            retries=0,
        )
        seq = int(messenger.pending_acks[msg_id]["sequence"])
        return msg_id, seq

    async def send_no_ack() -> tuple[str, int]:
        msg_id = await messenger.send(
            "hive.verify.result",
            {"ok": True},
            require_ack=False,
            retries=0,
        )
        seq = int(messenger._outbox_index[msg_id])
        return msg_id, seq

    ack_msg, ack_seq = asyncio.run(send_ack())
    noack_msg, noack_seq = asyncio.run(send_no_ack())

    ack_path = messenger.outbox_dir / f"{ack_seq:012d}_{ack_msg}.json"
    noack_path = messenger.outbox_dir / f"{noack_seq:012d}_{noack_msg}.json"
    assert ack_path.exists()
    assert noack_path.exists()

    cleared = messenger.record_ack(ack_msg, sequence=ack_seq)
    assert cleared is True
    assert not ack_path.exists()
    assert noack_path.exists()
    assert ack_msg not in messenger._outbox_index
    assert noack_msg in messenger._outbox_index
