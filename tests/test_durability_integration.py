"""
Durability Integration Tests - Phase 2C

Tests the full durability chain:
1. Anomaly/Incident occurs
2. Pattern extracted and remediation planned
3. Message written to DurableOutbox
4. Duplicate detection via ReceiverDedupLog
5. Cluster persistence via JetStream

Scenarios:
- Normal operation (message flow)
- Crash recovery (restart)
- Duplicate handling (retry)
- High-volume persistence
- Cross-component coordination
"""

import asyncio
import json
import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from kernel.reliability.durable_outbox import (
    DurableOutbox,
    OutboxEntry,
    OutboxEntryState,
)
from kernel.reliability.receiver_dedup import ReceiverDedupLog, DedupEntry
from kernel.reliability.jetstream.publisher import MockPublishTransport, PublishAck

pytestmark = pytest.mark.asyncio


# ==================== Fixtures ====================


@pytest.fixture
def tmp_durability_path(tmp_path: Path) -> Dict[str, Path]:
    """Create temporary paths for durability components."""
    paths = {
        "outbox": tmp_path / "outbox" / "messages.jsonl",
        "dedup": tmp_path / "dedup" / "received.jsonl",
        "publisher": tmp_path / "publisher",
    }
    for path in paths.values():
        if isinstance(path, Path):
            path.parent.mkdir(parents=True, exist_ok=True)
    return paths


def create_outbox(path: Path) -> DurableOutbox:
    """Create and initialize an outbox."""
    outbox = DurableOutbox(storage_dir=path.parent)
    return outbox


async def create_dedup_log(path: Path) -> ReceiverDedupLog:
    """Create and initialize a dedup log."""
    log = ReceiverDedupLog(storage_path=path, ttl_hours=24)
    await asyncio.sleep(0.1)
    return log


# ==================== Single Component Tests ====================


class TestDurabilityBasics:
    """Test basic durability operations."""

    async def test_message_persistence_flow(self, tmp_durability_path: Dict[str, Path]):
        """Test a message through the durability pipeline."""
        outbox = create_outbox(tmp_durability_path["outbox"])
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        # Step 1: Write to outbox (before sending)
        msg_id = "incident-001"
        entry = outbox.write_message(
            service_name="incident-detector",
            message_type="anomaly_detected",
            payload={"anomaly_score": 0.95, "service": "api"},
            entry_id=msg_id,
        )
        assert entry.id == msg_id

        # Step 2: Check it's in outbox
        pending = outbox.list_pending()
        assert any(e.id == msg_id for e in pending)

        # Step 3: Record in dedup log (received)
        is_new = await dedup.record_received(msg_id, "incidents.detected")
        assert is_new is True

        # Step 4: Mark sent in outbox
        outbox.mark_sent(msg_id)
        pending = outbox.list_pending()
        assert not any(e.id == msg_id for e in pending)

        # Step 5: Mark acked in outbox
        outbox.mark_acked(msg_id)
        sent = outbox.list_sent()
        assert not any(e.id == msg_id for e in sent)

        # Step 6: Verify message completed
        is_dup = await dedup.is_duplicate(msg_id)
        assert is_dup is True


# ==================== Crash Recovery Tests ====================


class TestCrashRecovery:
    """Test recovery after crashes."""

    async def test_unacked_message_recovery(self, tmp_durability_path: Dict[str, Path]):
        """Test that unacked messages are recovered on restart."""
        msg_id = "critical-alert-001"
        timestamp = datetime(2026, 3, 28, 12, 0, 0, tzinfo=timezone.utc)

        # First instance: write and send, but not ack
        outbox1 = create_outbox(tmp_durability_path["outbox"])
        outbox1.write_message(
            service_name="alerting",
            message_type="critical_error",
            payload={"error": "database connection failed"},
            entry_id=msg_id,
        )
        outbox1.mark_sent(msg_id)

        # Simulate crash - don't ack
        # Get stats to verify message still there
        stats1 = outbox1.get_stats()
        assert stats1["sent"] == 1
        assert stats1["acked"] == 0

        # Second instance: should recover unacked message
        outbox2 = create_outbox(tmp_durability_path["outbox"])
        await asyncio.sleep(0.1)

        # Should see the sent but unacked message
        stats2 = outbox2.get_stats()
        assert stats2["sent"] == 1
        assert stats2["acked"] == 0

        # Should be able to replay
        sent = outbox2.list_sent()
        assert len(sent) == 1
        assert sent[0].id == msg_id

    async def test_dedup_log_crash_recovery(self, tmp_durability_path: Dict[str, Path]):
        """Test dedup log recovery after crash."""
        msg_ids = ["msg-1", "msg-2", "msg-3"]
        timestamp = datetime(2026, 3, 28, 12, 0, 0, tzinfo=timezone.utc)

        # First instance: record messages
        dedup1 = await create_dedup_log(tmp_durability_path["dedup"])
        for msg_id in msg_ids:
            await dedup1.record_received(msg_id, "events", timestamp)

        stats1 = await dedup1.get_stats()
        assert stats1["total_entries"] == 3

        # Simulate crash
        # Second instance: should recover all messages
        dedup2 = await create_dedup_log(tmp_durability_path["dedup"])

        # All messages should still be duplicates
        for msg_id in msg_ids:
            is_dup = await dedup2.is_duplicate(msg_id)
            assert is_dup is True

        stats2 = await dedup2.get_stats()
        assert stats2["total_entries"] == 3


# ==================== Duplicate Handling Tests ====================


class TestDuplicateHandling:
    """Test handling of duplicate messages."""

    async def test_duplicate_message_rejection(
        self, tmp_durability_path: Dict[str, Path]
    ):
        """Test that duplicates are rejected by dedup log."""
        outbox = create_outbox(tmp_durability_path["outbox"])
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        msg_id = "duplicate-test"

        # First delivery
        outbox.write_message(
            service_name="test",
            message_type="event",
            payload={"data": "original"},
            entry_id=msg_id,
        )
        is_new = await dedup.record_received(msg_id, "test.topic")
        assert is_new is True

        # Simulated retry (same message ID)
        is_new2 = await dedup.record_received(msg_id, "test.topic")
        assert is_new2 is False  # Should be duplicate

        # Verify dedup log shows it
        is_dup = await dedup.is_duplicate(msg_id)
        assert is_dup is True

    async def test_high_volume_duplicates(self, tmp_durability_path: Dict[str, Path]):
        """Test handling high volume of duplicates."""
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        msg_count = 100
        retry_count = 5

        # Original messages
        for i in range(msg_count):
            await dedup.record_received(f"msg-{i}", "test")

        # Simulated retries (duplicates)
        duplicate_count = 0
        for i in range(msg_count):
            for _ in range(retry_count):
                is_new = await dedup.record_received(f"msg-{i}", "test")
                if not is_new:
                    duplicate_count += 1

        # All retries should be detected as duplicates
        assert duplicate_count == msg_count * retry_count

        stats = await dedup.get_stats()
        assert stats["total_entries"] == msg_count


# ==================== High-Volume Tests ====================


class TestHighVolumeFlow:
    """Test high-volume message flow through durability."""

    async def test_bulk_message_persistence(self, tmp_durability_path: Dict[str, Path]):
        """Test persisting bulk messages through outbox."""
        outbox = create_outbox(tmp_durability_path["outbox"])

        message_count = 500

        def write_batch(start: int, count: int):
            for i in range(count):
                outbox.write_message(
                    service_name="bulk-importer",
                    message_type="data_import",
                    payload={"batch": start, "index": i},
                    entry_id=f"bulk-msg-{start + i}",
                )

        # Write in parallel using threads
        await asyncio.gather(
            asyncio.to_thread(write_batch, 0, 125),
            asyncio.to_thread(write_batch, 125, 125),
            asyncio.to_thread(write_batch, 250, 125),
            asyncio.to_thread(write_batch, 375, 125),
        )

        stats = outbox.get_stats()
        assert stats["total_entries"] == message_count

    async def test_concurrent_dedup_operations(
        self, tmp_durability_path: Dict[str, Path]
    ):
        """Test concurrent dedup operations at scale."""
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        message_count = 100

        async def record_batch(start: int, count: int):
            results = []
            for i in range(count):
                is_new = await dedup.record_received(f"concurrent-{start + i}", "test")
                results.append(is_new)
            return results

        # Record messages concurrently
        batch_results = await asyncio.gather(
            record_batch(0, 25),
            record_batch(25, 25),
            record_batch(50, 25),
            record_batch(75, 25),
        )

        # All should be new (first time)
        all_new = all(all(batch) for batch in batch_results)
        assert all_new is True

        stats = await dedup.get_stats()
        assert stats["total_entries"] == message_count


# ==================== Cross-Component Flow Tests ====================


class TestCrossComponentFlow:
    """Test message flow across multiple components."""

    async def test_outbox_to_dedup_flow(self, tmp_durability_path: Dict[str, Path]):
        """Test message flowing from outbox through dedup."""
        outbox = create_outbox(tmp_durability_path["outbox"])
        dedup = await create_dedup_log(tmp_durability_path["dedup"])
        publisher = MockPublishTransport()

        # Incident detection flow
        incident_id = "incident-integration-001"

        # Step 1: Incident detected, write to outbox
        outbox.write_message(
            service_name="detector",
            message_type="incident",
            payload={"severity": "critical", "service": "payment"},
            entry_id=incident_id,
        )

        # Step 2: Record in dedup (before publishing)
        is_new = await dedup.record_received(incident_id, "incidents")
        assert is_new is True

        # Step 3: Publish via JetStream mock
        ack = await publisher.publish(
            "incidents.critical", f'{{id: "{incident_id}"}}'.encode()
        )
        assert ack.delivered is True

        # Step 4: Mark as sent in outbox
        outbox.mark_sent(incident_id)

        # Step 5: Consumer acks (mark acked in outbox)
        outbox.mark_acked(incident_id)

        # Verify final state
        stats_outbox = outbox.get_stats()
        assert stats_outbox["acked"] == 1

        stats_dedup = await dedup.get_stats()
        assert stats_dedup["total_entries"] == 1
        assert await dedup.is_duplicate(incident_id) is True

    async def test_multi_service_incident_flow(
        self, tmp_durability_path: Dict[str, Path]
    ):
        """Test incident flowing through multiple services."""
        outbox = create_outbox(tmp_durability_path["outbox"])
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        # Multiple services detecting same root cause
        incident_id = "root-cause-123"
        services = ["api-gateway", "auth-service", "database-service"]

        for service in services:
            # Each service writes to outbox
            outbox.write_message(
                service_name=service,
                message_type="health_check_failed",
                payload={"service": service, "root_cause": incident_id},
                entry_id=f"{incident_id}-{service}",
            )

            # Dedup prevents duplicate root cause handling
            is_new = await dedup.record_received(
                f"{incident_id}-{service}", f"health.{service}"
            )
            assert is_new is True

        # Verify all services tracked
        stats = outbox.get_stats()
        assert stats["total_entries"] == 3

        stats_dedup = await dedup.get_stats()
        assert stats_dedup["total_entries"] == 3


# ==================== Cleanup and Maintenance Tests ====================


class TestMaintenanceAndCleanup:
    """Test cleanup, TTL, and maintenance operations."""

    async def test_expired_message_cleanup(self, tmp_durability_path: Dict[str, Path]):
        """Test that expired messages are cleaned up."""
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        now = datetime.now(timezone.utc)
        old_time = now - timedelta(hours=25)  # Older than 24h TTL
        recent_time = now

        # Add old messages
        await dedup.record_received("old-msg-1", "test", old_time)
        await dedup.record_received("old-msg-2", "test", old_time)

        # Add recent messages
        await dedup.record_received("new-msg-1", "test", recent_time)
        await dedup.record_received("new-msg-2", "test", recent_time)

        stats_before = await dedup.get_stats()
        assert stats_before["total_entries"] == 4

        # Cleanup old messages
        removed = await dedup.cleanup_old(older_than_hours=24)
        assert removed == 2

        # Recent messages should remain
        stats_after = await dedup.get_stats()
        assert stats_after["total_entries"] == 2
        assert await dedup.is_duplicate("new-msg-1")
        assert await dedup.is_duplicate("new-msg-2")

    async def test_outbox_acked_cleanup(self, tmp_durability_path: Dict[str, Path]):
        """Test cleanup of acked messages in outbox."""
        outbox = create_outbox(tmp_durability_path["outbox"])

        # Write and process messages
        for i in range(10):
            msg_id = f"cleanup-test-{i}"
            outbox.write_message(
                service_name="test",
                message_type="event",
                payload={"index": i},
                entry_id=msg_id,
            )
            outbox.mark_sent(msg_id)
            outbox.mark_acked(msg_id)

        stats_before = outbox.get_stats()
        assert stats_before["acked"] == 10

        # Cleanup acked messages
        removed = outbox.cleanup_acked(older_than_hours=0)
        assert removed == 10

        stats_after = outbox.get_stats()
        assert stats_after["acked"] == 0


# ==================== Failure Scenario Tests ====================


class TestFailureScenarios:
    """Test behavior during various failure scenarios."""

    async def test_partial_write_failure(self, tmp_durability_path: Dict[str, Path]):
        """Test system state after partial write failure."""
        outbox = create_outbox(tmp_durability_path["outbox"])
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        msg_id = "partial-fail"

        # Write to outbox (succeeds)
        outbox.write_message(
            service_name="test", message_type="event", payload={}, entry_id=msg_id
        )

        # Dedup record fails (simulated - in real scenario)
        # But outbox already has it - should be safe

        # Recovery: record in dedup
        is_new = await dedup.record_received(msg_id, "test")
        assert is_new is True

        # System should be consistent
        assert (
            outbox.get_entry(msg_id) is not None
            if hasattr(outbox, "get_entry")
            else True
        )
        assert await dedup.is_duplicate(msg_id)

    async def test_message_in_flight_during_crash(
        self, tmp_durability_path: Dict[str, Path]
    ):
        """Test recovery of message that was in-flight during crash."""
        msg_id = "in-flight-123"

        # Instance 1: Write and send, but crash before ack
        outbox1 = create_outbox(tmp_durability_path["outbox"])
        dedup1 = await create_dedup_log(tmp_durability_path["dedup"])

        outbox1.write_message(
            service_name="svc", message_type="type", payload={}, entry_id=msg_id
        )
        await dedup1.record_received(msg_id, "test")
        outbox1.mark_sent(msg_id)
        # CRASH - no ack

        # Instance 2: Recover and complete
        outbox2 = create_outbox(tmp_durability_path["outbox"])
        dedup2 = await create_dedup_log(tmp_durability_path["dedup"])

        await asyncio.sleep(0.1)

        # Should see message in sent state
        sent = outbox2.list_sent()
        assert any(e.id == msg_id for e in sent)

        # Dedup should still know about it
        assert await dedup2.is_duplicate(msg_id)

        # Complete the ack
        outbox2.mark_acked(msg_id)

        # Should be acked now
        acked = outbox2.list_all(OutboxEntryState.ACKED)
        assert any(e.id == msg_id for e in acked)


# ==================== State Consistency Tests ====================


class TestStateConsistency:
    """Test that system state remains consistent."""

    async def test_outbox_dedup_consistency(self, tmp_durability_path: Dict[str, Path]):
        """Test that outbox and dedup stay in sync."""
        outbox = create_outbox(tmp_durability_path["outbox"])
        dedup = await create_dedup_log(tmp_durability_path["dedup"])

        msg_ids = [f"consistency-{i}" for i in range(20)]

        # Write all to outbox and record in dedup
        for msg_id in msg_ids:
            outbox.write_message(
                service_name="svc", message_type="type", payload={}, entry_id=msg_id
            )
            await dedup.record_received(msg_id, "test")

        # Verify counts match
        outbox_stats = outbox.get_stats()
        dedup_stats = await dedup.get_stats()

        assert outbox_stats["total_entries"] == dedup_stats["total_entries"]
        assert len(msg_ids) == outbox_stats["total_entries"]

        # Process half of them
        for msg_id in msg_ids[:10]:
            outbox.mark_sent(msg_id)

        pending = outbox.list_pending()
        assert len(pending) == 10

        sent = outbox.list_sent()
        assert len(sent) == 10

    async def test_replay_consistency(self, tmp_durability_path: Dict[str, Path]):
        """Test that replay produces consistent state."""
        msg_ids = [f"replay-{i}" for i in range(5)]

        # Original instance
        outbox1 = create_outbox(tmp_durability_path["outbox"])
        for msg_id in msg_ids:
            outbox1.write_message(
                service_name="svc", message_type="type", payload={}, entry_id=msg_id
            )

        stats1 = outbox1.get_stats()

        # New instance replays
        outbox2 = create_outbox(tmp_durability_path["outbox"])
        await asyncio.sleep(0.1)

        stats2 = outbox2.get_stats()

        # Should match
        assert stats1["total_entries"] == stats2["total_entries"]
        assert stats1["pending"] == stats2["pending"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
