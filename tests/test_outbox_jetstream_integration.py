"""
Integration tests for DurableOutbox + JetStream hybrid durability (Phase 3.2.5)

Tests the integration between Phase 3.0 (DurableOutbox) and Phase 3.2 (JetStream):
- write_message() now publishes to JetStream after local write
- JetStream metadata tracked in OutboxEntry
- Restart recovery checks JetStream replication status
- Backward compatible: works with or without JetStream

Architecture:
- Phase 3.0: Local disk persistence (primary, synchronous)
- Phase 3.2: JetStream replication (secondary, asynchronous)
- Hybrid model: Local write MUST succeed; JetStream is best-effort
"""

import pytest
import asyncio
import tempfile
import shutil
from pathlib import Path

from kernel.reliability.durable_outbox import (
    DurableOutbox,
    OutboxEntry,
    OutboxStatus,
)
from kernel.reliability.jetstream.publisher import (
    JetStreamPublisher,
    MockPublishTransport,
    PublishAck,
)


@pytest.fixture
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def temp_dir():
    """Create temporary directory for outbox data."""
    tmp = tempfile.mkdtemp()
    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture
def jetstream_publisher():
    """Create JetStreamPublisher with mock transport."""
    transport = MockPublishTransport(latency_ms=10)
    return JetStreamPublisher(
        agent_id="test-agent",
        hive_id="test-hive",
        transport=transport,
    )


@pytest.fixture
def outbox_with_jetstream(temp_dir, jetstream_publisher):
    """Create DurableOutbox with JetStream integration enabled."""
    outbox = DurableOutbox(root_dir=temp_dir, jetstream_publisher=jetstream_publisher)
    return outbox


@pytest.fixture
def outbox_without_jetstream(temp_dir):
    """Create DurableOutbox without JetStream (Phase 3.0 only)."""
    outbox = DurableOutbox(root_dir=temp_dir, jetstream_publisher=None)
    return outbox


# ============================================================================
# HYBRID WRITE FLOW
# ============================================================================

@pytest.mark.asyncio
async def test_write_message_with_jetstream(outbox_with_jetstream):
    """Test write_message publishes to both local disk and JetStream."""
    await outbox_with_jetstream._load_entries()
    
    message = {"message_id": "msg-001", "data": "test"}
    entry = await outbox_with_jetstream.write_message(
        message=message,
        target_topic="test.topic",
    )
    
    # Phase 3.0: Written to local disk
    assert entry.entry_id is not None
    assert entry.message_id == "msg-001"
    assert entry.status == OutboxStatus.PENDING.value
    
    # Phase 3.2: Published to JetStream
    assert entry.jetstream_published is True
    assert entry.jetstream_sequence is not None
    assert entry.jetstream_sequence > 0
    assert entry.jetstream_stream == "stream_test_topic"  # Stream name sanitizes dots


@pytest.mark.asyncio
async def test_write_message_without_jetstream(outbox_without_jetstream):
    """Test write_message works without JetStream (backward compatible)."""
    await outbox_without_jetstream._load_entries()
    
    message = {"message_id": "msg-002", "data": "test"}
    entry = await outbox_without_jetstream.write_message(
        message=message,
        target_topic="test.topic",
    )
    
    # Phase 3.0: Written to local disk
    assert entry.entry_id is not None
    assert entry.message_id == "msg-002"
    
    # Phase 3.2: No JetStream metadata
    assert entry.jetstream_published is False
    assert entry.jetstream_sequence is None
    assert entry.jetstream_stream is None


@pytest.mark.asyncio
async def test_write_message_jetstream_timeout_fallback(temp_dir):
    """Test write succeeds even if JetStream times out (fallback)."""
    # Create publisher with slow transport that will timeout
    transport = MockPublishTransport(latency_ms=6000)  # 6 seconds > 5s timeout
    publisher = JetStreamPublisher("agent", "hive", transport)
    
    outbox = DurableOutbox(root_dir=temp_dir, jetstream_publisher=publisher)
    await outbox._load_entries()
    
    message = {"message_id": "msg-003", "data": "test"}
    
    # Should not raise exception even though JetStream times out
    entry = await outbox.write_message(
        message=message,
        target_topic="test.topic",
    )
    
    # Phase 3.0: Written to local disk (success)
    assert entry.entry_id is not None
    assert entry.status == OutboxStatus.PENDING.value
    
    # Phase 3.2: JetStream publish failed
    assert entry.jetstream_published is False
    assert entry.last_error is not None


@pytest.mark.asyncio
async def test_write_message_jetstream_error_fallback(temp_dir):
    """Test write succeeds even if JetStream connection fails."""
    # Create publisher with failing transport
    transport = MockPublishTransport(should_fail=True)
    publisher = JetStreamPublisher("agent", "hive", transport)
    
    outbox = DurableOutbox(root_dir=temp_dir, jetstream_publisher=publisher)
    await outbox._load_entries()
    
    message = {"message_id": "msg-004", "data": "test"}
    entry = await outbox.write_message(
        message=message,
        target_topic="test.topic",
    )
    
    # Phase 3.0: Local write succeeds
    assert entry.entry_id is not None
    
    # Phase 3.2: JetStream publish failed
    assert entry.jetstream_published is False


# ============================================================================
# RESTART RECOVERY
# ============================================================================

@pytest.mark.asyncio
async def test_startup_recover_already_replicated(outbox_with_jetstream):
    """Test restart recovery skips already-replicated messages."""
    await outbox_with_jetstream._load_entries()
    
    # Write message (gets replicated to JetStream)
    message = {"message_id": "msg-005", "data": "test"}
    entry = await outbox_with_jetstream.write_message(
        message=message,
        target_topic="test.topic",
    )
    
    assert entry.jetstream_published is True
    
    # Simulate restart recovery
    stats = await outbox_with_jetstream.on_startup_recover()
    
    # Should recognize already replicated
    assert stats["total_pending"] == 1
    assert stats["jetstream_already_replicated"] == 1
    assert stats["jetstream_republished"] == 0


@pytest.mark.asyncio
async def test_startup_recover_republish_missing(temp_dir, jetstream_publisher):
    """Test restart recovery republishes messages not yet in JetStream."""
    # Create outbox without JetStream, write message
    outbox_no_js = DurableOutbox(root_dir=temp_dir, jetstream_publisher=None)
    await outbox_no_js._load_entries()
    
    message = {"message_id": "msg-006", "data": "test"}
    entry = await outbox_no_js.write_message(
        message=message,
        target_topic="test.topic",
    )
    
    assert entry.jetstream_published is False
    
    # Simulate restart with JetStream enabled
    outbox_with_js = DurableOutbox(root_dir=temp_dir, jetstream_publisher=jetstream_publisher)
    await outbox_with_js._load_entries()
    
    stats = await outbox_with_js.on_startup_recover()
    
    # Should republish to JetStream
    assert stats["total_pending"] == 1
    assert stats["jetstream_republished"] == 1
    assert stats["jetstream_already_replicated"] == 0


@pytest.mark.asyncio
async def test_startup_recover_without_jetstream(outbox_without_jetstream):
    """Test restart recovery without JetStream (Phase 3.0 only)."""
    await outbox_without_jetstream._load_entries()
    
    message = {"message_id": "msg-007", "data": "test"}
    await outbox_without_jetstream.write_message(
        message=message,
        target_topic="test.topic",
    )
    
    stats = await outbox_without_jetstream.on_startup_recover()
    
    # No JetStream, all messages local only
    assert stats["total_pending"] == 1
    assert stats["local_only"] == 1
    assert stats["jetstream_republished"] == 0


@pytest.mark.asyncio
async def test_startup_recover_no_pending(outbox_with_jetstream):
    """Test restart recovery with no pending messages."""
    await outbox_with_jetstream._load_entries()
    
    stats = await outbox_with_jetstream.on_startup_recover()
    
    assert stats["total_pending"] == 0
    assert stats["jetstream_already_replicated"] == 0
    assert stats["jetstream_republished"] == 0


# ============================================================================
# HEALTH CHECK
# ============================================================================

@pytest.mark.asyncio
async def test_health_check_with_jetstream(outbox_with_jetstream):
    """Test health check includes JetStream status."""
    await outbox_with_jetstream._load_entries()
    
    health = await outbox_with_jetstream.health_check()
    
    assert health["jetstream_enabled"] is True
    assert "total_entries" in health
    assert "counts" in health


@pytest.mark.asyncio
async def test_health_check_without_jetstream(outbox_without_jetstream):
    """Test health check without JetStream."""
    await outbox_without_jetstream._load_entries()
    
    health = await outbox_without_jetstream.health_check()
    
    assert health["jetstream_enabled"] is False


# ============================================================================
# BACKWARD COMPATIBILITY
# ============================================================================

@pytest.mark.asyncio
async def test_backward_compatible_all_phase_30_tests_pass(temp_dir):
    """Test all Phase 3.0 tests still pass with JetStream code present."""
    # This is a meta-test: if test_durable_outbox_persistence.py still passes,
    # then Phase 3.2 integration is backward compatible
    
    # Create outbox without JetStream (Phase 3.0 mode)
    outbox = DurableOutbox(root_dir=temp_dir, jetstream_publisher=None)
    await outbox._load_entries()
    
    # All Phase 3.0 operations should work exactly as before
    message = {"message_id": "msg-008", "data": "test"}
    entry = await outbox.write_message(message, "test.topic")
    
    assert entry.status == OutboxStatus.PENDING.value
    
    await outbox.mark_sent(entry.entry_id)
    assert (await outbox.get_entry(entry.entry_id)).status == OutboxStatus.SENT.value
    
    await outbox.mark_acked("msg-008")
    assert (await outbox.get_entry(entry.entry_id)).status == OutboxStatus.ACKED.value


@pytest.mark.asyncio
async def test_outbox_entry_new_fields_optional(temp_dir):
    """Test OutboxEntry new fields are optional (backward compat)."""
    outbox = DurableOutbox(root_dir=temp_dir, jetstream_publisher=None)
    await outbox._load_entries()
    
    message = {"message_id": "msg-009", "data": "test"}
    entry = await outbox.write_message(message, "test.topic")
    
    # New fields present with default values
    assert hasattr(entry, "jetstream_sequence")
    assert hasattr(entry, "jetstream_stream")
    assert hasattr(entry, "jetstream_published")
    
    # Default values
    assert entry.jetstream_sequence is None
    assert entry.jetstream_stream is None
    assert entry.jetstream_published is False
