"""
Tests for Durable Outbox - Write-ahead logging for message delivery.

Tests cover:
- Message persistence and retrieval
- State transitions (PENDING → SENT → ACKED)
- Startup replay
- Cleanup of delivered messages
- Statistics tracking
- Singleton pattern
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta
import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from kernel.reliability.durable_outbox import (
    DurableOutbox,
    OutboxEntry,
    OutboxEntryState,
    get_outbox,
    reset_outbox,
)


@pytest.fixture
def temp_dir():
    """Create temporary directory for outbox."""
    temp = tempfile.mkdtemp()
    yield temp
    shutil.rmtree(temp, ignore_errors=True)


@pytest.fixture
def outbox(temp_dir):
    """Create fresh outbox instance."""
    reset_outbox()
    return DurableOutbox(storage_dir=temp_dir)


class TestOutboxEntry:
    """Test OutboxEntry data class."""

    def test_entry_creation(self):
        """Test creating an outbox entry."""
        entry = OutboxEntry(
            service_name="gateway",
            message_type="incident.pattern.extract.v1",
            payload={"pattern_id": "pat-001", "severity": "critical"},
        )

        assert entry.state == OutboxEntryState.PENDING
        assert entry.service_name == "gateway"
        assert entry.message_type == "incident.pattern.extract.v1"
        assert entry.payload["pattern_id"] == "pat-001"
        assert entry.retry_count == 0

    def test_entry_serialization(self):
        """Test entry serialization to dict."""
        entry = OutboxEntry(
            service_name="api", message_type="test.message", payload={"data": "test"}
        )

        d = entry.to_dict()
        assert d["service_name"] == "api"
        assert d["state"] == "pending"
        assert d["payload"]["data"] == "test"

    def test_entry_deserialization(self):
        """Test entry deserialization from dict."""
        data = {
            "id": "entry-123",
            "state": "sent",
            "service_name": "gateway",
            "message_type": "incident.pattern",
            "payload": {"id": "pat-001"},
            "created_at": "2026-03-28T12:00:00Z",
            "sent_at": "2026-03-28T12:00:05Z",
            "acked_at": None,
            "retry_count": 1,
            "max_retries": 3,
            "error_message": None,
        }

        entry = OutboxEntry.from_dict(data)

        assert entry.id == "entry-123"
        assert entry.state == OutboxEntryState.SENT
        assert entry.service_name == "gateway"
        assert entry.retry_count == 1


class TestDurableOutboxPersistence:
    """Test message persistence and file I/O."""

    def test_write_message(self, outbox):
        """Test writing a message to outbox."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={"test": "data"}
        )

        assert entry.state == OutboxEntryState.PENDING
        assert entry.service_name == "api"
        assert outbox.outbox_file.exists()

    def test_message_persisted_to_file(self, outbox):
        """Test that message is actually written to file."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={"test": "data"}
        )

        # Read file directly
        with open(outbox.outbox_file, "r") as f:
            content = f.read()

        assert entry.id in content
        assert "test" in content

    def test_write_multiple_messages(self, outbox):
        """Test writing multiple messages."""
        entries = []
        for i in range(5):
            entry = outbox.write_message(
                service_name=f"service-{i}", message_type="test", payload={"index": i}
            )
            entries.append(entry)

        assert len(outbox._entries) == 5
        assert outbox.get_stats()["total_entries"] == 5

    def test_get_entry(self, outbox):
        """Test retrieving a specific entry."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={"data": "test"}
        )

        retrieved = outbox.get_entry(entry.id)
        assert retrieved is not None
        assert retrieved.id == entry.id
        assert retrieved.service_name == "api"

    def test_get_nonexistent_entry(self, outbox):
        """Test retrieving nonexistent entry returns None."""
        result = outbox.get_entry("nonexistent-id")
        assert result is None


class TestStateTransitions:
    """Test state transitions (PENDING → SENT → ACKED)."""

    def test_mark_sent(self, outbox):
        """Test marking message as sent."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={}
        )

        updated = outbox.mark_sent(entry.id)

        assert updated.state == OutboxEntryState.SENT
        assert updated.sent_at is not None
        assert updated.retry_count == 0

    def test_mark_acked(self, outbox):
        """Test marking message as acknowledged."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={}
        )
        outbox.mark_sent(entry.id)

        updated = outbox.mark_acked(entry.id)

        assert updated.state == OutboxEntryState.ACKED
        assert updated.acked_at is not None

    def test_mark_failed(self, outbox):
        """Test marking message as failed."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={}
        )
        outbox.mark_sent(entry.id)

        updated = outbox.mark_failed(entry.id, "Timeout error")

        assert updated.error_message == "Timeout error"
        assert updated.retry_count == 1

    def test_complete_lifecycle(self, outbox):
        """Test complete message lifecycle."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={"data": "test"}
        )

        # PENDING
        assert entry.state == OutboxEntryState.PENDING

        # PENDING → SENT
        sent = outbox.mark_sent(entry.id)
        assert sent.state == OutboxEntryState.SENT

        # SENT → ACKED
        acked = outbox.mark_acked(entry.id)
        assert acked.state == OutboxEntryState.ACKED

    def test_cannot_mark_acked_from_unknown_state(self, outbox):
        """Test that marking already acked as acked fails gracefully."""
        entry = outbox.write_message(
            service_name="api", message_type="test", payload={}
        )
        outbox.mark_acked(entry.id)

        # Try to mark again
        result = outbox.mark_acked(entry.id)
        assert result is None


class TestListOperations:
    """Test querying entries by state."""

    def test_list_pending(self, outbox):
        """Test listing pending entries."""
        for i in range(3):
            outbox.write_message(f"service-{i}", "test", {})

        for i in range(2):
            entry = outbox.list_pending()[0]
            outbox.mark_sent(entry.id)

        pending = outbox.list_pending()
        assert len(pending) == 1

    def test_list_sent(self, outbox):
        """Test listing sent entries."""
        for i in range(3):
            entry = outbox.write_message(f"service-{i}", "test", {})
            if i < 2:
                outbox.mark_sent(entry.id)

        sent = outbox.list_sent()
        assert len(sent) == 2

    def test_list_all(self, outbox):
        """Test listing all entries."""
        for i in range(5):
            outbox.write_message(f"service-{i}", "test", {})

        all_entries = outbox.list_all()
        assert len(all_entries) == 5

    def test_list_all_by_state(self, outbox):
        """Test listing by specific state."""
        for i in range(3):
            entry = outbox.write_message(f"service-{i}", "test", {})
            outbox.mark_sent(entry.id)

        sent = outbox.list_all(state=OutboxEntryState.SENT)
        assert len(sent) == 3

        pending = outbox.list_all(state=OutboxEntryState.PENDING)
        assert len(pending) == 0


class TestStartupReplay:
    """Test recovery and replay on restart."""

    def test_load_from_file_on_startup(self, temp_dir):
        """Test that entries are loaded from file on startup."""
        # Create first outbox
        outbox1 = DurableOutbox(storage_dir=temp_dir)
        entry = outbox1.write_message(
            service_name="api", message_type="test", payload={"data": "test"}
        )
        entry_id = entry.id
        del outbox1

        # Create second outbox (simulating restart)
        outbox2 = DurableOutbox(storage_dir=temp_dir)

        retrieved = outbox2.get_entry(entry_id)
        assert retrieved is not None
        assert retrieved.service_name == "api"

    def test_replay_pending(self, outbox):
        """Test getting all messages that need replay."""
        # Create messages with different states
        pending = outbox.write_message("service-1", "test", {})

        sent = outbox.write_message("service-2", "test", {})
        outbox.mark_sent(sent.id)

        acked = outbox.write_message("service-3", "test", {})
        outbox.mark_sent(acked.id)
        outbox.mark_acked(acked.id)

        to_replay = outbox.replay_pending()

        # Should include PENDING and SENT, but not ACKED
        ids = [e.id for e in to_replay]
        assert pending.id in ids
        assert sent.id in ids
        assert acked.id not in ids
        assert len(to_replay) == 2

    def test_replay_persists_state(self, temp_dir):
        """Test that replay restores correct state."""
        # Create outbox with messages in various states
        outbox1 = DurableOutbox(storage_dir=temp_dir)

        entry1 = outbox1.write_message("service", "test", {})
        entry2 = outbox1.write_message("service", "test", {})
        outbox1.mark_sent(entry2.id)
        entry3 = outbox1.write_message("service", "test", {})
        outbox1.mark_sent(entry3.id)
        outbox1.mark_acked(entry3.id)

        del outbox1

        # Restart and verify states
        outbox2 = DurableOutbox(storage_dir=temp_dir)

        assert outbox2.get_entry(entry1.id).state == OutboxEntryState.PENDING
        assert outbox2.get_entry(entry2.id).state == OutboxEntryState.SENT
        assert outbox2.get_entry(entry3.id).state == OutboxEntryState.ACKED


class TestCleanup:
    """Test cleanup of delivered messages."""

    def test_cleanup_acked_messages(self, outbox):
        """Test removing acknowledged messages."""
        for i in range(5):
            entry = outbox.write_message(f"service-{i}", "test", {})
            outbox.mark_sent(entry.id)
            outbox.mark_acked(entry.id)

        count = outbox.cleanup_acked(older_than_hours=0)

        assert count == 5
        assert len(outbox._entries) == 0

    def test_cleanup_respects_ttl(self, outbox):
        """Test that cleanup respects TTL."""
        entry_old = outbox.write_message("service", "test", {})
        outbox.mark_sent(entry_old.id)
        outbox.mark_acked(entry_old.id)

        # Simulate old ack time
        entry_obj = outbox.get_entry(entry_old.id)
        old_time = datetime.utcnow() - timedelta(hours=25)
        entry_obj.acked_at = old_time.isoformat() + "Z"

        entry_recent = outbox.write_message("service", "test", {})
        outbox.mark_sent(entry_recent.id)
        outbox.mark_acked(entry_recent.id)

        # Cleanup entries older than 24 hours
        count = outbox.cleanup_acked(older_than_hours=24)

        assert count == 1
        assert len(outbox._entries) == 1
        assert outbox.get_entry(entry_recent.id) is not None

    def test_cleanup_leaves_pending(self, outbox):
        """Test that cleanup doesn't remove PENDING entries."""
        pending = outbox.write_message("service", "test", {})

        acked = outbox.write_message("service", "test", {})
        outbox.mark_sent(acked.id)
        outbox.mark_acked(acked.id)

        count = outbox.cleanup_acked(older_than_hours=0)

        assert count == 1
        assert outbox.get_entry(pending.id) is not None


class TestStatistics:
    """Test statistics and metrics."""

    def test_get_stats(self, outbox):
        """Test getting outbox statistics."""
        for i in range(3):
            entry = outbox.write_message(f"service-{i}", "test", {})
            if i < 2:
                outbox.mark_sent(entry.id)

        stats = outbox.get_stats()

        assert stats["total_entries"] == 3
        assert stats["pending"] == 1
        assert stats["sent"] == 2
        assert stats["acked"] == 0

    def test_stats_reflect_state_changes(self, outbox):
        """Test that stats update with state changes."""
        entry = outbox.write_message("service", "test", {})
        assert outbox.get_stats()["pending"] == 1

        outbox.mark_sent(entry.id)
        assert outbox.get_stats()["pending"] == 0
        assert outbox.get_stats()["sent"] == 1

        outbox.mark_acked(entry.id)
        assert outbox.get_stats()["sent"] == 0
        assert outbox.get_stats()["acked"] == 1


class TestSingleton:
    """Test singleton pattern."""

    def test_get_outbox_singleton(self, temp_dir):
        """Test that get_outbox returns singleton."""
        reset_outbox()

        outbox1 = get_outbox(storage_dir=temp_dir)
        outbox2 = get_outbox(storage_dir=temp_dir)

        assert outbox1 is outbox2

    def test_singleton_persistence(self, temp_dir):
        """Test that singleton persists data."""
        reset_outbox()

        outbox1 = get_outbox(storage_dir=temp_dir)
        entry = outbox1.write_message("service", "test", {})
        entry_id = entry.id

        outbox2 = get_outbox(storage_dir=temp_dir)
        retrieved = outbox2.get_entry(entry_id)

        assert retrieved is not None


class TestEdgeCases:
    """Test edge cases and error conditions."""

    def test_empty_outbox(self, outbox):
        """Test operations on empty outbox."""
        assert outbox.list_pending() == []
        assert outbox.list_sent() == []
        assert outbox.replay_pending() == []

    def test_clear_all(self, outbox):
        """Test clearing all entries."""
        outbox.write_message("service", "test", {})
        outbox.write_message("service", "test", {})

        outbox.clear_all()

        assert len(outbox._entries) == 0

    def test_idempotent_entry_id(self, outbox):
        """Test writing with specific entry ID for idempotency."""
        entry_id = "my-custom-id-123"

        entry = outbox.write_message("service", "test", {}, entry_id=entry_id)

        assert entry.id == entry_id
        assert outbox.get_entry(entry_id) is not None
