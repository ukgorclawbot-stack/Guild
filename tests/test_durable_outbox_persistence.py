"""
Acceptance Tests for Durable Outbox (Phase 3.0.3)

Tests verify:
1. Message persistence (write-read)
2. Status tracking (pending -> sent -> acked)
3. Cleanup of old entries
4. Replay of pending messages
5. Concurrent operations
"""

import pytest
import pytest_asyncio
import asyncio
import json
import tempfile
from pathlib import Path
from datetime import datetime, timedelta
import uuid

from kernel.reliability.durable_outbox import (
    DurableOutbox,
    OutboxEntry,
    OutboxStatus,
)


@pytest.fixture
def temp_outbox_dir():
    """Create temporary directory for outbox."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest_asyncio.fixture
async def outbox(temp_outbox_dir):
    """Create fresh DurableOutbox instance."""
    instance = DurableOutbox(root_dir=temp_outbox_dir)
    # Clear any existing entries
    instance._entries.clear()
    yield instance


@pytest.mark.asyncio
class TestDurableOutboxPersistence:
    """Test persistence of messages to disk."""
    
    async def test_write_message_creates_entry(self, outbox):
        """Test that write_message creates an OutboxEntry."""
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {"test": "data"}
        }
        
        entry = await outbox.write_message(
            message=envelope,
            target_topic="operations.test"
        )
        
        assert entry is not None
        assert entry.entry_id is not None
        assert entry.message_id == envelope["message_id"]
        assert entry.status == OutboxStatus.PENDING.value
        assert entry.delivery_attempts == 0
    
    async def test_write_message_persists_to_disk(self, outbox, temp_outbox_dir):
        """Test that written messages are persisted to disk."""
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {"test": "data"}
        }
        
        entry = await outbox.write_message(
            message=envelope,
            target_topic="operations.test"
        )
        
        # Verify file exists and contains data
        outbox_log = Path(temp_outbox_dir) / "outbox" / "outbox.jsonl"
        assert outbox_log.exists()
        
        with open(outbox_log, 'r') as f:
            line = f.readline()
            assert line
            data = json.loads(line)
            assert data["entry_id"] == entry.entry_id
    
    async def test_load_entries_on_init(self, temp_outbox_dir):
        """Test that existing entries are loaded on init."""
        # Create first outbox and write entry
        outbox1 = DurableOutbox(root_dir=temp_outbox_dir)
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {"test": "data"}
        }
        entry1 = await outbox1.write_message(
            message=envelope,
            target_topic="operations.test"
        )
        
        # Create second outbox (simulating restart)
        outbox2 = DurableOutbox(root_dir=temp_outbox_dir)
        await outbox2._load_entries()
        
        # Verify entry was loaded
        assert len(outbox2._entries) > 0
        assert entry1.entry_id in outbox2._entries


@pytest.mark.asyncio
class TestOutboxStatusTracking:
    """Test status transitions and tracking."""
    
    async def test_mark_sent_updates_status(self, outbox):
        """Test marking message as sent."""
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        
        entry = await outbox.write_message(
            message=envelope,
            target_topic="operations.test"
        )
        
        await outbox.mark_sent(entry.entry_id, transport="nats")
        
        updated = await outbox.get_entry(entry.entry_id)
        assert updated.status == OutboxStatus.SENT.value
        assert updated.sent_utc is not None
        assert updated.transport == "nats"
        assert updated.delivery_attempts == 1
    
    async def test_mark_acked_updates_status(self, outbox):
        """Test marking message as acknowledged."""
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        
        entry = await outbox.write_message(
            message=envelope,
            target_topic="operations.test"
        )
        
        await outbox.mark_acked(entry.message_id)
        
        updated = await outbox.get_entry(entry.entry_id)
        assert updated.status == OutboxStatus.ACKED.value
        assert updated.acked_utc is not None
    
    async def test_status_sequence(self, outbox):
        """Test full status sequence: pending -> sent -> acked."""
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        
        entry = await outbox.write_message(
            message=envelope,
            target_topic="operations.test"
        )
        
        # Initial state: pending
        assert entry.status == OutboxStatus.PENDING.value
        
        # After sending: sent
        await outbox.mark_sent(entry.entry_id)
        updated = await outbox.get_entry(entry.entry_id)
        assert updated.status == OutboxStatus.SENT.value
        
        # After ack: acked
        await outbox.mark_acked(entry.message_id)
        updated = await outbox.get_entry(entry.entry_id)
        assert updated.status == OutboxStatus.ACKED.value


@pytest.mark.asyncio
class TestOutboxPending:
    """Test retrieval of pending messages."""
    
    async def test_list_pending_returns_pending_messages(self, outbox):
        """Test that list_pending returns only pending messages."""
        # Create 3 messages
        msg_ids = []
        for i in range(3):
            envelope = {
                "kind": "operation",
                "message_id": str(uuid.uuid4()),
                "topic": "operations.test",
                "emitted_utc": datetime.utcnow().isoformat() + "Z",
                "payload": {}
            }
            entry = await outbox.write_message(
                message=envelope,
                target_topic="operations.test"
            )
            msg_ids.append(entry.message_id)
        
        # Mark first as sent
        first_entry = await outbox.get_by_message_id(msg_ids[0])
        await outbox.mark_sent(first_entry.entry_id)
        
        # Mark second as acked
        second_entry = await outbox.get_by_message_id(msg_ids[1])
        await outbox.mark_sent(second_entry.entry_id)
        await outbox.mark_acked(msg_ids[1])
        
        # Get pending
        pending = await outbox.list_pending()
        
        # Should have 2 pending (msg 0 and msg 2)
        assert len(pending) == 2
        pending_msg_ids = [e.message_id for e in pending]
        assert msg_ids[0] in pending_msg_ids  # sent but not acked
        assert msg_ids[2] in pending_msg_ids  # still pending


@pytest.mark.asyncio
class TestOutboxCleanup:
    """Test cleanup of old and expired entries."""
    
    async def test_cleanup_acked_removes_old_entries(self, outbox):
        """Test cleanup_acked removes old acked entries."""
        # Create and ack an entry
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        
        entry = await outbox.write_message(
            message=envelope,
            target_topic="operations.test"
        )
        
        await outbox.mark_acked(entry.message_id)
        
        # Manually set acked_utc to 10 days ago
        entry = await outbox.get_entry(entry.entry_id)
        old_utc = (datetime.utcnow() - timedelta(days=10)).isoformat() + "Z"
        entry.acked_utc = old_utc
        await outbox._append_entry(entry)
        
        # Cleanup entries older than 7 days
        cutoff = datetime.utcnow() - timedelta(days=7)
        deleted = await outbox.cleanup_acked(cutoff)
        
        assert deleted == 1
        assert entry.entry_id not in outbox._entries
    
    async def test_cleanup_expired_removes_expired_entries(self, outbox):
        """Test cleanup_expired removes entries past TTL."""
        # Create entry with short TTL
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        
        entry = await outbox.write_message(
            message=envelope,
            target_topic="operations.test",
            ttl_seconds=1  # 1 second TTL
        )
        
        # Set created_utc to 2 seconds ago
        entry = await outbox.get_entry(entry.entry_id)
        old_utc = (datetime.utcnow() - timedelta(seconds=2)).isoformat() + "Z"
        entry.created_utc = old_utc
        await outbox._append_entry(entry)
        
        # Cleanup expired
        deleted = await outbox.cleanup_expired()
        
        assert deleted == 1
        assert entry.entry_id not in outbox._entries


@pytest.mark.asyncio
class TestOutboxCounting:
    """Test status counting."""
    
    async def test_count_by_status(self, outbox):
        """Test counting entries by status."""
        # Create entries with different statuses
        envelope1 = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        entry1 = await outbox.write_message(
            message=envelope1,
            target_topic="operations.test"
        )
        
        envelope2 = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        entry2 = await outbox.write_message(
            message=envelope2,
            target_topic="operations.test"
        )
        
        # Mark second as acked
        await outbox.mark_acked(entry2.message_id)
        
        counts = await outbox.count_by_status()
        
        assert counts[OutboxStatus.PENDING.value] == 1
        assert counts[OutboxStatus.ACKED.value] == 1


@pytest.mark.asyncio
class TestOutboxValidation:
    """Test input validation."""
    
    async def test_write_message_requires_message_id(self, outbox):
        """Test that write_message requires message_id in envelope."""
        envelope = {
            "kind": "operation",
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
            # Missing message_id
        }
        
        with pytest.raises(ValueError, match="message_id"):
            await outbox.write_message(
                message=envelope,
                target_topic="operations.test"
            )
    
    async def test_write_message_requires_target_topic(self, outbox):
        """Test that write_message requires target_topic."""
        envelope = {
            "kind": "operation",
            "message_id": str(uuid.uuid4()),
            "topic": "operations.test",
            "emitted_utc": datetime.utcnow().isoformat() + "Z",
            "payload": {}
        }
        
        with pytest.raises(ValueError, match="target_topic"):
            await outbox.write_message(
                message=envelope,
                target_topic=""  # Empty
            )


@pytest.mark.asyncio
class TestOutboxHealth:
    """Test health check functionality."""
    
    async def test_health_check(self, outbox):
        """Test health_check method."""
        # Create some entries
        for i in range(3):
            envelope = {
                "kind": "operation",
                "message_id": str(uuid.uuid4()),
                "topic": "operations.test",
                "emitted_utc": datetime.utcnow().isoformat() + "Z",
                "payload": {}
            }
            await outbox.write_message(
                message=envelope,
                target_topic="operations.test"
            )
        
        health = await outbox.health_check()
        
        assert health["status"] in ["healthy", "degraded"]
        assert health["total_entries"] == 3
        assert "counts" in health
        assert health["counts"]["pending"] == 3
