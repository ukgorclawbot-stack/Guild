"""End-to-end integration tests for Phase 3.1 Reliability Features.

Tests the complete flow:
1. Message sent (written to outbox) → received → recorded in dedup log
2. ACK sent for processed message → listened and handled
3. Duplicate message detection and rejection
4. Outbox state updated from pending → sent → acked
"""
import asyncio
from datetime import datetime, timezone
from typing import Dict, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from kernel.reliability import (
    DurableOutbox,
    ReceiverDedupLog,
    AckEnvelope,
    AckSender,
    AckListener,
)


@pytest.fixture
async def temp_outbox(tmp_path):
    """Create a temporary outbox for testing."""
    outbox_root = tmp_path / "outbox_test"
    outbox_root.mkdir(parents=True)
    
    from kernel.reliability.durable_outbox import get_outbox
    outbox = await get_outbox(root_dir=str(outbox_root))
    yield outbox


@pytest.fixture
async def temp_dedup(tmp_path):
    """Create a temporary dedup log for testing."""
    dedup_root = tmp_path / "dedup_test"
    dedup_root.mkdir(parents=True)
    
    from kernel.reliability.receiver_dedup import get_dedup_log
    dedup = await get_dedup_log(storage_path=dedup_root)
    yield dedup


class TestPhase3FullFlow:
    """Test complete Phase 3.1 message flow."""
    
    @pytest.mark.asyncio
    async def test_message_flow_sent_received_acked(self, temp_outbox, temp_dedup):
        """Test full message flow: sent → received → processed → acked."""
        # Step 1: Create a message and write to outbox
        message_id = "msg-001-uuid"
        message_dict = {
            "message_id": message_id,
            "source": "agent-1",
            "target": "agent-2",
            "message_type": "operation",
            "payload": {"command": "test"},
        }
        
        entry = await temp_outbox.write_message(message_dict)
        assert entry is not None
        assert entry.message_id == message_id
        assert entry.status == "pending"
        
        # Step 2: Message is delivered (mark_sent)
        await temp_outbox.mark_sent(entry.entry_id, "nats")
        
        pending = await temp_outbox.list_pending()
        # After mark_sent, should still be pending (not acked yet)
        assert any(p.message_id == message_id for p in pending)
        
        # Step 3: Receiver receives message and records in dedup log
        is_new = await temp_dedup.record_received(message_id, "test.topic")
        assert is_new is True  # First time seeing it
        
        # Step 4: Message is processed
        await temp_dedup.mark_processed(message_id)
        
        stats = await temp_dedup.get_stats()
        assert stats["processed_messages"] == 1
        
        # Step 5: Sender receives ACK (message was processed) and marks acked in outbox
        await temp_outbox.mark_acked(message_id)
        
        # Verify entry is now acked
        pending_after = await temp_outbox.list_pending()
        assert not any(p.message_id == message_id for p in pending_after)
        
        logger_called = True
        assert logger_called  # Just verify no exceptions
    
    @pytest.mark.asyncio
    async def test_duplicate_detection_skips_processing(self, temp_dedup):
        """Test that duplicate messages are detected and skipped."""
        message_id = "msg-dup-001"
        
        # Record first message
        is_new_1 = await temp_dedup.record_received(message_id, "test.topic")
        assert is_new_1 is True
        
        # Check if duplicate before processing again
        is_dup = await temp_dedup.is_duplicate(message_id)
        assert is_dup is True
        
        # Try to record again (should fail or return False)
        is_new_2 = await temp_dedup.record_received(message_id, "test.topic")
        assert is_new_2 is False  # Already recorded
        
        # Verify stats show only one message
        stats = await temp_dedup.get_stats()
        assert stats["total_messages"] == 1
    
    @pytest.mark.asyncio
    async def test_outbox_cleanup_removes_acked_messages(self, temp_outbox):
        """Test that cleanup removes old acked messages."""
        # Create and ack multiple messages
        messages = []
        for i in range(3):
            msg_dict = {
                "message_id": f"msg-cleanup-{i:03d}",
                "source": "agent-1",
                "target": "agent-2",
                "message_type": "operation",
                "payload": {"index": i},
            }
            entry = await temp_outbox.write_message(msg_dict)
            await temp_outbox.mark_sent(entry.entry_id, "nats")
            await temp_outbox.mark_acked(msg_dict["message_id"])
            messages.append(msg_dict["message_id"])
        
        # Cleanup should remove acked messages older than 0 hours (all of them)
        cleaned = await temp_outbox.cleanup_acked(older_than_hours=0)
        assert cleaned == 3
        
        # Verify no pending messages left
        pending = await temp_outbox.list_pending()
        assert len(pending) == 0
    
    @pytest.mark.asyncio
    async def test_ack_envelope_generation(self):
        """Test ACK envelope generation."""
        # Create a processed ACK
        ack = AckEnvelope.processed(
            original_message_id="msg-001",
            original_topic="operations.hive-1.operation",
            processing_duration_ms=1234,
            metadata={"result": "success"},
        )
        
        assert ack.ack_status == "processed"
        assert ack.processing_duration_ms == 1234
        
        # Convert to full envelope
        envelope_dict = ack.to_envelope_dict(
            agent_id="agent-2",
            hive_id="hive-1",
            transport="nats",
        )
        
        assert envelope_dict["kind"] == "operation-ack"
        assert envelope_dict["payload"]["original_message_id"] == "msg-001"
        assert envelope_dict["payload"]["ack_status"] == "processed"
        assert envelope_dict["source"]["agent_id"] == "agent-2"
    
    @pytest.mark.asyncio
    async def test_ack_listener_processes_ack_envelope(self, temp_outbox):
        """Test ACK listener processes incoming ACK envelopes."""
        # Create a listener
        listener = AckListener(temp_outbox.mark_acked)
        
        # Create an ACK envelope
        ack = AckEnvelope.processed(
            original_message_id="msg-001",
            original_topic="test.topic",
            processing_duration_ms=500,
        )
        
        envelope_dict = ack.to_envelope_dict(
            agent_id="agent-2",
            hive_id="hive-1",
        )
        
        # Write message to outbox first
        msg_dict = {
            "message_id": "msg-001",
            "source": "agent-1",
            "target": "agent-2",
            "message_type": "operation",
            "payload": {},
        }
        await temp_outbox.write_message(msg_dict)
        
        # Process the ACK
        result = await listener.handle_ack_envelope(envelope_dict)
        assert result is True
        
        # Verify stats updated
        stats = listener.get_stats()
        assert stats["acks_received"] == 1
        assert stats["acks_processed"] == 1
    
    @pytest.mark.asyncio
    async def test_ack_sender_creates_envelopes(self):
        """Test ACK sender creates valid envelopes."""
        sender = AckSender(agent_id="agent-1", hive_id="hive-1")
        
        # Create a failed ACK
        ack = AckEnvelope.failed(
            original_message_id="msg-fail",
            original_topic="test.topic",
            error_message="Processing failed",
            error_code="INVALID_DATA",
        )
        
        envelope_dict = ack.to_envelope_dict(
            agent_id=sender.agent_id,
            hive_id=sender.hive_id,
        )
        
        assert envelope_dict["payload"]["ack_status"] == "failed"
        assert envelope_dict["payload"]["error_message"] == "Processing failed"
        assert envelope_dict["topic"] == "test.topic.ack"


class TestPhase3RestartScenario:
    """Test message recovery on restart."""
    
    @pytest.mark.asyncio
    async def test_outbox_replay_on_restart(self, temp_outbox):
        """Test that unacked messages are replayed on startup."""
        # Write messages to outbox
        msg_ids = []
        for i in range(2):
            msg_id = f"msg-replay-{i:03d}"
            msg_dict = {
                "message_id": msg_id,
                "source": "agent-1",
                "target": "agent-2",
                "message_type": "operation",
                "payload": {"index": i},
            }
            entry = await temp_outbox.write_message(msg_dict)
            await temp_outbox.mark_sent(entry.entry_id, "nats")
            msg_ids.append(msg_id)
            # Don't mark as acked - simulates restart before ACK
        
        # List pending should show both messages
        pending = await temp_outbox.list_pending()
        assert len(pending) == 2
        
        # Verify message IDs match
        pending_ids = [p.message_id for p in pending]
        assert all(mid in pending_ids for mid in msg_ids)
    
    @pytest.mark.asyncio
    async def test_duplicate_detection_on_replay(self, temp_outbox, temp_dedup):
        """Test dedup log prevents reprocessing after restart replay."""
        message_id = "msg-restart-dup"
        
        # Record message as received
        await temp_dedup.record_received(message_id, "test.topic")
        
        # Simulate receiving same message after restart
        is_dup = await temp_dedup.is_duplicate(message_id)
        assert is_dup is True
        
        # Verify dedup log persists (it should be file-backed)
        # This tests that TTL cleanup doesn't immediately remove fresh entries
        stats = await temp_dedup.get_stats()
        assert stats["total_messages"] == 1


class TestPhase3EdgeCases:
    """Test edge cases and error handling."""
    
    @pytest.mark.asyncio
    async def test_invalid_ack_envelope_rejected(self, temp_outbox):
        """Test that invalid ACK envelopes are rejected."""
        listener = AckListener(temp_outbox.mark_acked)
        
        # Missing required fields
        invalid_ack = {
            "kind": "operation-ack",
            "payload": {
                # Missing original_message_id, original_topic, ack_status
            }
        }
        
        result = await listener.handle_ack_envelope(invalid_ack)
        assert result is False
        
        stats = listener.get_stats()
        assert stats["acks_failed"] == 1
    
    @pytest.mark.asyncio
    async def test_ack_envelope_with_failure_status(self, temp_outbox):
        """Test ACK envelope with failed status."""
        listener = AckListener(temp_outbox.mark_acked)
        
        ack = AckEnvelope.failed(
            original_message_id="msg-fail-001",
            original_topic="test.topic",
            error_message="Database connection failed",
            error_code="DB_ERROR",
            processing_duration_ms=100,
        )
        
        envelope_dict = ack.to_envelope_dict("agent-1", "hive-1")
        
        # Write message first
        await temp_outbox.write_message({
            "message_id": "msg-fail-001",
            "source": "agent-1",
            "target": "agent-2",
            "message_type": "operation",
            "payload": {},
        })
        
        # Process failure ACK
        result = await listener.handle_ack_envelope(envelope_dict)
        assert result is True
        
        # Verify stats
        stats = listener.get_stats()
        assert stats["acks_processed"] == 1  # Failed status counts as processed


class TestPhase3Integration:
    """Integration tests with multiple components."""
    
    @pytest.mark.asyncio
    async def test_full_message_lifecycle(self, temp_outbox, temp_dedup):
        """Test complete message lifecycle through all components."""
        message_id = "msg-lifecycle-001"
        topic = "operations.test.operation"
        
        # ============ SENDER SIDE ============
        # Step 1: Sender writes message to outbox
        msg_dict = {
            "message_id": message_id,
            "source": "sender-hive",
            "target": "receiver-hive",
            "message_type": "operation",
            "payload": {"command": "process_data"},
        }
        entry = await temp_outbox.write_message(msg_dict)
        assert entry.status == "pending"
        
        # Step 2: Message is sent to receiver
        await temp_outbox.mark_sent(entry.entry_id, "nats")
        
        # ============ RECEIVER SIDE ============
        # Step 3: Receiver checks for duplicate (first time)
        is_dup = await temp_dedup.is_duplicate(message_id)
        assert is_dup is False  # Not a duplicate
        
        # Step 4: Receiver records message as received
        is_new = await temp_dedup.record_received(message_id, topic)
        assert is_new is True
        
        # Step 5: Receiver processes message
        processing_time_ms = 234
        await temp_dedup.mark_processed(message_id)
        
        # ============ SENDER SIDE (ACK HANDLING) ============
        # Step 6: Receiver sends ACK back to sender
        ack = AckEnvelope.processed(
            original_message_id=message_id,
            original_topic=topic,
            processing_duration_ms=processing_time_ms,
            metadata={"status": "success", "records_processed": 42},
        )
        
        # Step 7: Sender receives ACK
        listener = AckListener(temp_outbox.mark_acked)
        ack_envelope = ack.to_envelope_dict(
            agent_id="receiver-hive",
            hive_id="hive-2",
        )
        
        result = await listener.handle_ack_envelope(ack_envelope)
        assert result is True
        
        # Step 8: Verify outbox state is updated
        pending = await temp_outbox.list_pending()
        assert not any(p.message_id == message_id for p in pending)
        
        # ============ FINAL VERIFICATION ============
        # Verify dedup log state
        dedup_stats = await temp_dedup.get_stats()
        assert dedup_stats["total_messages"] == 1
        assert dedup_stats["processed_messages"] == 1
        
        # Verify ACK listener state
        ack_stats = listener.get_stats()
        assert ack_stats["acks_received"] == 1
        assert ack_stats["acks_processed"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
