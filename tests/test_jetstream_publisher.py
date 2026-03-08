"""
Test Suite for JetStreamPublisher (Phase 3.2)

Tests async publish with confirmation and fire-and-forget modes.
Tests timeout, error handling, and metrics tracking.
"""

import pytest
import asyncio
import json
from datetime import datetime

from kernel.reliability.jetstream.publisher import (
    JetStreamPublisher,
    PublishAck,
    PublishError,
    PublishTimeout,
    create_jetstream_publisher,
    MockPublishTransport,
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def event_loop():
    """Provide event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def publisher():
    """Create a JetStreamPublisher with mock transport."""
    return JetStreamPublisher(
        agent_id="test-agent",
        hive_id="test-hive",
        transport=MockPublishTransport(),
        default_timeout_seconds=5.0,
    )


@pytest.fixture
def sample_envelope():
    """Sample message envelope."""
    return {
        "message_id": "msg-001",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "payload": {"command": "test", "data": "value"},
    }


@pytest.fixture
def sample_subject():
    """Sample subject."""
    return "operations.guild.scheduler"


# ============================================================================
# Test: Basic Publishing
# ============================================================================

@pytest.mark.asyncio
async def test_publish_with_confirmation_basic(publisher, sample_subject, sample_envelope):
    """Test basic publish with confirmation."""
    ack = await publisher.publish_with_confirmation(
        sample_subject,
        sample_envelope,
    )
    
    assert ack.delivered is True
    assert ack.sequence > 0
    assert ack.replica_count >= 1
    assert ack.stream is not None
    assert ack.is_confirmed() is True


@pytest.mark.asyncio
async def test_publish_with_confirmation_timeout(sample_subject, sample_envelope):
    """Test that timeout error is raised."""
    transport = MockPublishTransport(latency_ms=1000.0)  # 1 second latency
    publisher = JetStreamPublisher(
        agent_id="test-agent",
        hive_id="test-hive",
        transport=transport,
        default_timeout_seconds=0.1,  # 100ms timeout
    )
    
    with pytest.raises(PublishTimeout):
        await publisher.publish_with_confirmation(
            sample_subject,
            sample_envelope,
            timeout_seconds=0.1,
        )


@pytest.mark.asyncio
async def test_publish_with_confirmation_failure(sample_subject, sample_envelope):
    """Test that publish error is propagated."""
    transport = MockPublishTransport(should_fail=True)
    publisher = JetStreamPublisher(
        agent_id="test-agent",
        hive_id="test-hive",
        transport=transport,
    )
    
    with pytest.raises(PublishError):
        await publisher.publish_with_confirmation(
            sample_subject,
            sample_envelope,
        )


@pytest.mark.asyncio
async def test_publish_and_forget(publisher, sample_subject, sample_envelope):
    """Test fire-and-forget publish."""
    # Should not raise
    await publisher.publish_and_forget(sample_subject, sample_envelope)
    
    # Metrics should not be updated (fire-and-forget)
    assert publisher._publish_count == 0  # Not counted as publish


@pytest.mark.asyncio
async def test_publish_with_confirmation_invalid_subject(publisher, sample_envelope):
    """Test that invalid subjects are rejected."""
    with pytest.raises(ValueError, match="Invalid subject"):
        await publisher.publish_with_confirmation(
            "",
            sample_envelope,
        )
    
    with pytest.raises(ValueError, match="Invalid subject"):
        await publisher.publish_with_confirmation(
            None,
            sample_envelope,
        )


@pytest.mark.asyncio
async def test_publish_with_confirmation_invalid_envelope(publisher, sample_subject):
    """Test that invalid envelopes are rejected."""
    with pytest.raises(ValueError, match="Envelope must be dict"):
        await publisher.publish_with_confirmation(
            sample_subject,
            "not a dict",
        )
    
    with pytest.raises(ValueError, match="Envelope must be dict"):
        await publisher.publish_with_confirmation(
            sample_subject,
            ["list", "not", "dict"],
        )


@pytest.mark.asyncio
async def test_publish_and_forget_invalid_subject(publisher, sample_envelope):
    """Test that publish-and-forget validates subject."""
    with pytest.raises(ValueError, match="Invalid subject"):
        await publisher.publish_and_forget("", sample_envelope)


@pytest.mark.asyncio
async def test_publish_and_forget_invalid_envelope(publisher, sample_subject):
    """Test that publish-and-forget validates envelope."""
    with pytest.raises(ValueError, match="Envelope must be dict"):
        await publisher.publish_and_forget(sample_subject, "not dict")


# ============================================================================
# Test: Metrics and Statistics
# ============================================================================

@pytest.mark.asyncio
async def test_metrics_after_successful_publish(publisher, sample_subject, sample_envelope):
    """Test metrics tracking after successful publish."""
    await publisher.publish_with_confirmation(sample_subject, sample_envelope)
    
    metrics = publisher.get_metrics()
    
    assert metrics["total_publishes"] == 1
    assert metrics["successful"] == 1
    assert metrics["failed"] == 0
    assert metrics["timeout"] == 0
    assert metrics["success_rate"] == 100.0
    assert metrics["average_latency_ms"] > 0


@pytest.mark.asyncio
async def test_metrics_after_failed_publish(sample_subject, sample_envelope):
    """Test metrics tracking after failed publish."""
    transport = MockPublishTransport(should_fail=True)
    publisher = JetStreamPublisher(
        agent_id="test-agent",
        hive_id="test-hive",
        transport=transport,
    )
    
    try:
        await publisher.publish_with_confirmation(sample_subject, sample_envelope)
    except PublishError:
        pass
    
    metrics = publisher.get_metrics()
    
    assert metrics["total_publishes"] == 1
    assert metrics["successful"] == 0
    assert metrics["failed"] == 1
    assert metrics["timeout"] == 0
    assert metrics["success_rate"] == 0.0


@pytest.mark.asyncio
async def test_metrics_after_timeout(sample_subject, sample_envelope):
    """Test metrics tracking after timeout."""
    transport = MockPublishTransport(latency_ms=1000.0)
    publisher = JetStreamPublisher(
        agent_id="test-agent",
        hive_id="test-hive",
        transport=transport,
        default_timeout_seconds=0.05,
    )
    
    try:
        await publisher.publish_with_confirmation(
            sample_subject,
            sample_envelope,
            timeout_seconds=0.05,
        )
    except PublishTimeout:
        pass
    
    metrics = publisher.get_metrics()
    
    assert metrics["total_publishes"] == 1
    assert metrics["timeout"] == 1
    assert metrics["failed"] == 0


@pytest.mark.asyncio
async def test_metrics_reset(publisher, sample_subject, sample_envelope):
    """Test metrics reset."""
    await publisher.publish_with_confirmation(sample_subject, sample_envelope)
    
    metrics1 = publisher.get_metrics()
    assert metrics1["total_publishes"] == 1
    
    publisher.reset_metrics()
    
    metrics2 = publisher.get_metrics()
    assert metrics2["total_publishes"] == 0
    assert metrics2["successful"] == 0


@pytest.mark.asyncio
async def test_average_latency_calculation(publisher, sample_subject, sample_envelope):
    """Test average latency calculation."""
    # Publish multiple times
    for _ in range(3):
        await publisher.publish_with_confirmation(sample_subject, sample_envelope)
    
    metrics = publisher.get_metrics()
    
    assert metrics["average_latency_ms"] > 0
    assert metrics["successful"] == 3


# ============================================================================
# Test: History Tracking
# ============================================================================

@pytest.mark.asyncio
async def test_history_tracking(publisher, sample_subject, sample_envelope):
    """Test that publish history is tracked."""
    await publisher.publish_with_confirmation(sample_subject, sample_envelope)
    
    history = publisher.get_history()
    
    assert len(history) == 1
    assert history[0]["mode"] == "confirmed"
    assert history[0]["subject"] == sample_subject
    assert "sequence" in history[0]


@pytest.mark.asyncio
async def test_history_limit(publisher, sample_subject, sample_envelope):
    """Test history limit parameter."""
    # Publish many times
    for i in range(100):
        subject = f"{sample_subject}.{i}"
        await publisher.publish_with_confirmation(subject, sample_envelope)
    
    # Get limited history
    history = publisher.get_history(limit=10)
    
    assert len(history) == 10


@pytest.mark.asyncio
async def test_history_empty(publisher):
    """Test history when no publishes."""
    history = publisher.get_history()
    assert len(history) == 0


# ============================================================================
# Test: Health Check
# ============================================================================

@pytest.mark.asyncio
async def test_health_check_healthy(publisher, sample_subject, sample_envelope):
    """Test health check for healthy publisher."""
    await publisher.publish_with_confirmation(sample_subject, sample_envelope)
    
    health = await publisher.health_check()
    
    assert health["healthy"] is True
    assert health["agent_id"] == "test-agent"
    assert health["hive_id"] == "test-hive"
    assert "metrics" in health


@pytest.mark.asyncio
async def test_health_check_structure(publisher):
    """Test health check response structure."""
    health = await publisher.health_check()
    
    assert "healthy" in health
    assert "metrics" in health
    assert "agent_id" in health
    assert "hive_id" in health
    assert "timestamp" in health


# ============================================================================
# Test: Concurrency
# ============================================================================

@pytest.mark.asyncio
async def test_concurrent_publishes(publisher, sample_subject, sample_envelope):
    """Test concurrent publish operations."""
    # Publish concurrently
    tasks = [
        publisher.publish_with_confirmation(f"{sample_subject}.{i}", sample_envelope)
        for i in range(10)
    ]
    
    results = await asyncio.gather(*tasks)
    
    assert len(results) == 10
    assert all(ack.delivered for ack in results)
    
    metrics = publisher.get_metrics()
    assert metrics["total_publishes"] == 10
    assert metrics["successful"] == 10


@pytest.mark.asyncio
async def test_mixed_concurrent_operations(publisher, sample_subject, sample_envelope):
    """Test concurrent confirmed and forget publishes."""
    tasks = [
        publisher.publish_with_confirmation(f"{sample_subject}.confirm.{i}", sample_envelope)
        for i in range(5)
    ] + [
        publisher.publish_and_forget(f"{sample_subject}.forget.{i}", sample_envelope)
        for i in range(5)
    ]
    
    await asyncio.gather(*tasks)
    
    metrics = publisher.get_metrics()
    # Only confirmed publishes are counted
    assert metrics["total_publishes"] == 5


# ============================================================================
# Test: Custom Timeout
# ============================================================================

@pytest.mark.asyncio
async def test_custom_timeout_override(sample_subject, sample_envelope):
    """Test custom timeout per call."""
    transport = MockPublishTransport(latency_ms=50.0)
    publisher = JetStreamPublisher(
        agent_id="test-agent",
        hive_id="test-hive",
        transport=transport,
        default_timeout_seconds=1.0,  # Default 1 second
    )
    
    # Should succeed with longer timeout
    ack = await publisher.publish_with_confirmation(
        sample_subject,
        sample_envelope,
        timeout_seconds=2.0,  # Override to 2 seconds
    )
    
    assert ack.delivered is True


# ============================================================================
# Test: Factory Function
# ============================================================================

@pytest.mark.asyncio
async def test_factory_function(sample_subject, sample_envelope):
    """Test factory function creation."""
    transport = MockPublishTransport()
    publisher = await create_jetstream_publisher(
        agent_id="factory-agent",
        hive_id="factory-hive",
        transport=transport,
    )
    
    assert publisher.agent_id == "factory-agent"
    assert publisher.hive_id == "factory-hive"
    
    # Should be able to publish
    ack = await publisher.publish_with_confirmation(
        sample_subject,
        sample_envelope,
    )
    assert ack.delivered is True


# ============================================================================
# Test: PublishAck Dataclass
# ============================================================================

@pytest.mark.asyncio
async def test_publish_ack_confirmed(publisher, sample_subject, sample_envelope):
    """Test PublishAck.is_confirmed() method."""
    ack = await publisher.publish_with_confirmation(
        sample_subject,
        sample_envelope,
    )
    
    assert ack.is_confirmed() is True
    assert ack.delivered is True
    assert ack.replica_count > 0


def test_publish_ack_not_confirmed():
    """Test PublishAck with unconfirmed state."""
    ack = PublishAck(
        stream="test",
        sequence=1,
        delivered=False,
        timestamp="2026-03-06T00:00:00Z",
        replica_count=0,
        latency_ms=0.0,
    )
    
    assert ack.is_confirmed() is False


# ============================================================================
# Test: Complex Envelopes
# ============================================================================

@pytest.mark.asyncio
async def test_publish_large_envelope(publisher, sample_subject):
    """Test publishing large envelope."""
    large_envelope = {
        "data": "x" * 100000,  # 100KB string
        "nested": {
            "level1": {
                "level2": {
                    "level3": list(range(1000)),
                }
            }
        },
    }
    
    ack = await publisher.publish_with_confirmation(
        sample_subject,
        large_envelope,
    )
    
    assert ack.delivered is True


@pytest.mark.asyncio
async def test_publish_special_characters(publisher, sample_subject):
    """Test publishing envelope with special characters."""
    envelope = {
        "emoji": "🚀🎉🔥",
        "unicode": "你好世界",
        "special": "!@#$%^&*()",
        "quotes": 'He said "Hello"',
        "newlines": "Line1\nLine2\nLine3",
    }
    
    ack = await publisher.publish_with_confirmation(
        sample_subject,
        envelope,
    )
    
    assert ack.delivered is True


# ============================================================================
# Test: Subject Naming
# ============================================================================

@pytest.mark.asyncio
async def test_various_subject_patterns(publisher, sample_envelope):
    """Test publishing to various subject patterns."""
    subjects = [
        "single",
        "multiple.level.topic",
        "operations.guild.scheduler",
        "events.system.startup",
        "metrics.performance.latency",
    ]
    
    for subject in subjects:
        ack = await publisher.publish_with_confirmation(
            subject,
            sample_envelope,
        )
        assert ack.delivered is True
        assert subject in ack.stream or subject.replace(".", "_") in ack.stream
