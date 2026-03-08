#!/usr/bin/env python
"""Simple integration test script for Phase 3.1 reliability features.

This script validates the basic functionality of the ACK envelope, sender, and listener.
"""
import asyncio
import sys
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from kernel.reliability import (
    AckEnvelope,
    AckSender,
    AckListener,
    DurableOutbox,
)


async def test_ack_envelope():
    """Test ACK envelope generation."""
    print("\n📋 Testing ACK Envelope Generation...")
    
    # Test processed ACK
    ack = AckEnvelope.processed(
        original_message_id="msg-001",
        original_topic="operations.hive-1.operation",
        processing_duration_ms=1234,
        metadata={"result": "success"},
    )
    
    assert ack.ack_status == "processed"
    assert ack.original_message_id == "msg-001"
    print("  ✅ Processed ACK created successfully")
    
    # Test failed ACK
    ack_failed = AckEnvelope.failed(
        original_message_id="msg-002",
        original_topic="operations.hive-1.operation",
        error_message="Processing failed",
        error_code="ERROR_001",
    )
    
    assert ack_failed.ack_status == "failed"
    assert ack_failed.error_code == "ERROR_001"
    print("  ✅ Failed ACK created successfully")
    
    # Test received ACK
    ack_received = AckEnvelope.received(
        original_message_id="msg-003",
        original_topic="operations.hive-1.operation",
    )
    
    assert ack_received.ack_status == "received"
    print("  ✅ Received ACK created successfully")


async def test_ack_sender():
    """Test ACK sender."""
    print("\n📤 Testing ACK Sender...")
    
    sender = AckSender(agent_id="agent-1", hive_id="hive-1")
    
    # Create an ACK
    ack = AckEnvelope.processed(
        original_message_id="msg-sender-test",
        original_topic="test.topic",
        processing_duration_ms=500,
    )
    
    # Convert to envelope dict
    envelope = ack.to_envelope_dict(
        agent_id=sender.agent_id,
        hive_id=sender.hive_id,
        transport="nats"
    )
    
    assert envelope["kind"] == "operation-ack"
    assert envelope["payload"]["original_message_id"] == "msg-sender-test"
    assert envelope["source"]["agent_id"] == "agent-1"
    assert envelope["topic"] == "test.topic.ack"
    print("  ✅ ACK envelope created and formatted correctly")


async def test_ack_listener():
    """Test ACK listener."""
    print("\n👂 Testing ACK Listener...")
    
    # Mock outbox mark_acked function
    async def mock_mark_acked(message_id: str):
        print(f"    [Mock] Marked message {message_id} as acked")
    
    listener = AckListener(mock_mark_acked)
    
    # Create an ACK envelope
    ack = AckEnvelope.processed(
        original_message_id="msg-listener-test",
        original_topic="test.topic",
        processing_duration_ms=250,
    )
    
    envelope_dict = ack.to_envelope_dict("agent-1", "hive-1")
    
    # Process the ACK
    result = await listener.handle_ack_envelope(envelope_dict)
    assert result is True
    print("  ✅ ACK envelope processed successfully")
    
    # Check stats
    stats = listener.get_stats()
    assert stats["acks_received"] == 1
    assert stats["acks_processed"] == 1
    assert stats["acks_failed"] == 0
    print(f"  ✅ ACK listener stats: {stats}")


async def test_invalid_ack_handling():
    """Test invalid ACK handling."""
    print("\n⚠️  Testing Invalid ACK Handling...")
    
    async def mock_mark_acked(message_id: str):
        pass
    
    listener = AckListener(mock_mark_acked)
    
    # Test with missing required fields
    invalid_ack = {
        "kind": "operation-ack",
        "payload": {}  # Missing required fields
    }
    
    result = await listener.handle_ack_envelope(invalid_ack)
    assert result is False
    print("  ✅ Invalid ACK correctly rejected")
    
    stats = listener.get_stats()
    assert stats["acks_failed"] == 1
    print(f"  ✅ Stats reflect failure: {stats}")


async def test_ack_status_variants():
    """Test different ACK status types."""
    print("\n🔄 Testing ACK Status Variants...")
    
    statuses = ["received", "processed", "failed"]
    
    for status in statuses:
        if status == "received":
            ack = AckEnvelope.received("msg-123", "topic.test")
        elif status == "processed":
            ack = AckEnvelope.processed("msg-123", "topic.test", 100)
        else:  # failed
            ack = AckEnvelope.failed("msg-123", "topic.test", "Error message")
        
        assert ack.ack_status == status
        env = ack.to_envelope_dict("agent-1", "hive-1")
        assert env["payload"]["ack_status"] == status
        print(f"  ✅ ACK status '{status}' works correctly")


async def main():
    """Run all tests."""
    print("=" * 70)
    print("Phase 3.1 Reliability Features - Integration Test Suite")
    print("=" * 70)
    
    try:
        await test_ack_envelope()
        await test_ack_sender()
        await test_ack_listener()
        await test_invalid_ack_handling()
        await test_ack_status_variants()
        
        print("\n" + "=" * 70)
        print("✅ ALL TESTS PASSED")
        print("=" * 70)
        return 0
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
