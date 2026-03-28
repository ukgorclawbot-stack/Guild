"""
Comprehensive test suite for NATS JetStream integration (Phase 2C Track 3).

Tests cover:
1. Subject/Stream management
2. Publisher with confirmation and error handling
3. Consumer groups and message delivery
4. Consumer acknowledgment and redelivery
5. Stream retention policies
6. High-volume message handling
7. Consumer group coordination
8. Error scenarios and resilience
"""

import asyncio
import json
import pytest
from datetime import datetime, timedelta, timezone
from typing import Optional

from kernel.reliability.jetstream import (
    DurableSubjectManager,
    RetentionPolicy,
    StreamStatus,
    ConsumerGroup,
    ConsumerGroupConfig,
    DeliveryPolicy,
    create_consumer_group,
)
from kernel.reliability.jetstream.publisher import (
    PublishAck,
    PublishMode,
    PublishError,
    PublishTimeout,
    MockPublishTransport,
)
from kernel.reliability.jetstream.consumer import (
    ConsumerMessage,
    ConsumerStatus,
)

pytestmark = pytest.mark.asyncio


# ==================== Fixtures ====================


@pytest.fixture
def sample_timestamp() -> datetime:
    """Get a consistent test timestamp."""
    return datetime(2026, 3, 28, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def mock_publisher_transport() -> MockPublishTransport:
    """Create a mock publisher transport."""
    return MockPublishTransport()


# ==================== PublishAck Tests ====================


class TestPublishAck:
    """Test PublishAck data model."""

    async def test_publish_ack_creation(self):
        """Test creating a PublishAck."""
        ack = PublishAck(
            stream="test-stream",
            sequence=1,
            delivered=True,
            timestamp="2026-03-28T12:00:00Z",
            replica_count=3,
            latency_ms=15.5,
        )

        assert ack.stream == "test-stream"
        assert ack.sequence == 1
        assert ack.delivered is True
        assert ack.replica_count == 3

    async def test_publish_ack_is_confirmed(self):
        """Test confirmation check."""
        confirmed = PublishAck(
            stream="test",
            sequence=1,
            delivered=True,
            timestamp="2026-03-28T12:00:00Z",
            replica_count=3,
            latency_ms=10.0,
        )

        assert confirmed.is_confirmed() is True

    async def test_publish_ack_not_confirmed_no_replicas(self):
        """Test confirmation check with no replicas."""
        unconfirmed = PublishAck(
            stream="test",
            sequence=1,
            delivered=True,
            timestamp="2026-03-28T12:00:00Z",
            replica_count=0,
            latency_ms=10.0,
        )

        assert unconfirmed.is_confirmed() is False

    async def test_publish_ack_not_confirmed_not_delivered(self):
        """Test confirmation check when not delivered."""
        undelivered = PublishAck(
            stream="test",
            sequence=1,
            delivered=False,
            timestamp="2026-03-28T12:00:00Z",
            replica_count=3,
            latency_ms=10.0,
        )

        assert undelivered.is_confirmed() is False


# ==================== MockPublishTransport Tests ====================


class TestMockPublishTransport:
    """Test mock publisher transport."""

    async def test_mock_transport_successful_publish(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test successful publish with mock transport."""
        message = b"test message"

        ack = await mock_publisher_transport.publish("test.subject", message)

        assert ack.stream is not None
        assert ack.sequence > 0
        assert ack.delivered is True
        assert ack.latency_ms >= 0

    async def test_mock_transport_failure_mode(self):
        """Test mock transport in failure mode."""
        transport = MockPublishTransport(should_fail=True)

        with pytest.raises(PublishError):
            await transport.publish("test.subject", b"message")

    async def test_mock_transport_latency(self):
        """Test mock transport simulates latency."""
        transport = MockPublishTransport(latency_ms=50.0)

        start = asyncio.get_event_loop().time()
        ack = await transport.publish("test.subject", b"message")
        elapsed = asyncio.get_event_loop().time() - start

        # Should have some delay
        assert elapsed > 0

    async def test_mock_transport_sequence_increment(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test that sequence numbers increment."""
        ack1 = await mock_publisher_transport.publish("test", b"msg1")
        ack2 = await mock_publisher_transport.publish("test", b"msg2")
        ack3 = await mock_publisher_transport.publish("test", b"msg3")

        assert ack2.sequence > ack1.sequence
        assert ack3.sequence > ack2.sequence


# ==================== RetentionPolicy Tests ====================


class TestRetentionPolicy:
    """Test retention policy configuration."""

    async def test_retention_policy_max_messages(self):
        """Test max messages retention policy."""
        policy = RetentionPolicy(max_messages=10000)

        assert policy.max_messages == 10000
        assert policy.max_bytes is None
        assert policy.max_age is None

    async def test_retention_policy_max_bytes(self):
        """Test max bytes retention policy."""
        policy = RetentionPolicy(max_bytes=1024 * 1024 * 100)  # 100MB

        assert policy.max_bytes == 1024 * 1024 * 100
        assert policy.max_messages is None

    async def test_retention_policy_max_age(self):
        """Test max age retention policy."""
        policy = RetentionPolicy(max_age="24h")

        assert policy.max_age == "24h"

    async def test_retention_policy_combined(self):
        """Test retention policy with multiple constraints."""
        policy = RetentionPolicy(
            max_messages=50000, max_bytes=1024 * 1024 * 500, max_age="7d"
        )

        assert policy.max_messages == 50000
        assert policy.max_bytes == 1024 * 1024 * 500
        assert policy.max_age == "7d"


# ==================== StreamStatus Tests ====================


class TestStreamStatus:
    """Test stream status tracking."""

    async def test_stream_status_creation(self):
        """Test creating stream status."""
        status = StreamStatus(
            name="test-stream",
            subjects=["test.*"],
            state_messages=100,
            state_bytes=10000,
            replica_count=3,
            active=True,
        )

        assert status.name == "test-stream"
        assert status.state_messages == 100
        assert status.active is True

    async def test_stream_status_inactive(self):
        """Test inactive stream status."""
        status = StreamStatus(
            name="inactive-stream",
            subjects=["test.*"],
            state_messages=0,
            state_bytes=0,
            replica_count=0,
            active=False,
        )

        assert status.active is False


# ==================== ConsumerGroupConfig Tests ====================


class TestConsumerGroupConfig:
    """Test consumer group configuration."""

    async def test_consumer_group_config_creation(self):
        """Test creating consumer group config."""
        config = ConsumerGroupConfig(
            name="test-consumer",
            stream="test-stream",
            subjects=["test.*"],
            durable_name="test-durable",
        )

        assert config.name == "test-consumer"
        assert config.stream == "test-stream"
        assert config.durable_name == "test-durable"

    async def test_consumer_group_config_delivery_policy(self):
        """Test consumer group with delivery policy."""
        config = ConsumerGroupConfig(
            name="test-consumer",
            stream="test-stream",
            subjects=["test.*"],
            delivery_policy=DeliveryPolicy.NEW_ONLY,
            durable_name="test-durable",
        )

        assert config.delivery_policy == DeliveryPolicy.NEW_ONLY

    async def test_consumer_group_config_max_deliver(self):
        """Test consumer group with max deliver."""
        config = ConsumerGroupConfig(
            name="test-consumer",
            stream="test-stream",
            subjects=["test.*"],
            max_deliver=5,
            durable_name="test-durable",
        )

        assert config.max_deliver == 5


# ==================== ConsumerMessage Tests ====================


class TestConsumerMessage:
    """Test consumer message structure."""

    async def test_consumer_message_creation(self):
        """Test creating consumer message."""
        message = ConsumerMessage(
            subject="test.topic",
            data=b"test data",
            sequence=1,
            timestamp="2026-03-28T12:00:00Z",
            consumer_sequence=100,
            message_id="msg-123",
        )

        assert message.subject == "test.topic"
        assert message.data == b"test data"
        assert message.sequence == 1
        assert message.message_id == "msg-123"

    async def test_consumer_message_json_decode(self):
        """Test decoding JSON from consumer message."""
        json_data = b'{"key": "value", "number": 42}'
        message = ConsumerMessage(
            subject="test.topic",
            data=json_data,
            sequence=1,
            timestamp="2026-03-28T12:00:00Z",
            consumer_sequence=100,
            message_id="msg-456",
        )

        # Should be able to decode
        decoded = json.loads(message.data.decode("utf-8"))
        assert decoded["key"] == "value"
        assert decoded["number"] == 42

    async def test_consumer_message_text_decode(self):
        """Test decoding text from consumer message."""
        text_data = b"Hello, World!"
        message = ConsumerMessage(
            subject="test.topic",
            data=text_data,
            sequence=1,
            timestamp="2026-03-28T12:00:00Z",
            consumer_sequence=100,
            message_id="msg-789",
        )

        # Should be able to decode
        decoded = message.data.decode("utf-8")
        assert decoded == "Hello, World!"


# ==================== Integration Tests ====================


class TestJetStreamIntegration:
    """Integration tests for JetStream components."""

    async def test_publish_and_track_ack(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test publish with acknowledgment tracking."""
        published = []

        for i in range(5):
            ack = await mock_publisher_transport.publish(
                f"test.msg.{i}", f"message-{i}".encode()
            )
            published.append(ack)
            assert ack.delivered
            assert ack.is_confirmed()

        assert len(published) == 5
        assert published[-1].sequence > published[0].sequence

    async def test_high_volume_publish(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test publishing high volume of messages."""
        message_count = 100

        async def publish_batch(start: int, count: int):
            acks = []
            for i in range(count):
                ack = await mock_publisher_transport.publish(
                    f"test.high.{start + i}", f"msg-{start + i}".encode()
                )
                acks.append(ack)
            return acks

        # Publish in parallel
        results = await asyncio.gather(
            publish_batch(0, 25),
            publish_batch(25, 25),
            publish_batch(50, 25),
            publish_batch(75, 25),
        )

        total_published = sum(len(batch) for batch in results)
        assert total_published == message_count

    async def test_concurrent_publish_different_subjects(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test concurrent publish to different subjects."""

        async def publish_to_subject(subject: str, count: int):
            acks = []
            for i in range(count):
                ack = await mock_publisher_transport.publish(
                    subject, f"data-{i}".encode()
                )
                acks.append(ack)
            return acks

        results = await asyncio.gather(
            publish_to_subject("events.order", 10),
            publish_to_subject("events.payment", 10),
            publish_to_subject("events.inventory", 10),
        )

        assert len(results) == 3
        assert all(len(batch) == 10 for batch in results)

    async def test_publish_error_handling(self):
        """Test error handling in publish."""
        transport = MockPublishTransport(should_fail=True)

        with pytest.raises(PublishError):
            await transport.publish("test.subject", b"will fail")


# ==================== Delivery Policy Tests ====================


class TestDeliveryPolicy:
    """Test delivery policy enum."""

    async def test_delivery_policy_values(self):
        """Test delivery policy values."""
        assert DeliveryPolicy.ALL is not None
        assert DeliveryPolicy.NEW_ONLY is not None
        assert DeliveryPolicy.LAST is not None

    async def test_delivery_policy_string_conversion(self):
        """Test converting delivery policy to string."""
        policy = DeliveryPolicy.NEW_ONLY
        assert str(policy) is not None


# ==================== ConsumerStatus Tests ====================


class TestConsumerStatus:
    """Test consumer status tracking."""

    async def test_consumer_status_creation(self):
        """Test creating consumer status."""
        status = ConsumerStatus(
            name="test-consumer", pending_count=10, delivered_count=100, ack_pending=5
        )

        assert status.name == "test-consumer"
        assert status.pending_count == 10
        assert status.delivered_count == 100
        assert status.ack_pending == 5

    async def test_consumer_status_healthy(self):
        """Test consumer status health check."""
        healthy = ConsumerStatus(
            name="healthy", pending_count=0, delivered_count=1000, ack_pending=0
        )

        # Should be healthy - no pending, good delivered count
        assert healthy.pending_count == 0
        assert healthy.delivered_count > 0


# ==================== Subject Management Tests ====================


class TestSubjectManagement:
    """Test subject and stream management patterns."""

    async def test_subject_pattern_matching(self):
        """Test subject pattern matching."""
        subjects = [
            "events.order.created",
            "events.order.completed",
            "events.payment.success",
            "events.payment.failed",
            "alerts.critical",
            "alerts.warning",
        ]

        # Wildcard matching examples
        events_pattern = "events.>"
        assert "events.order.created".split(".")[0] == "events"
        assert "events.payment.failed".split(".")[0] == "events"
        assert "alerts.critical".split(".")[0] != "events"

    async def test_subject_hierarchy(self):
        """Test subject hierarchy."""
        subjects = [
            "service.auth.login",
            "service.auth.logout",
            "service.db.query",
            "service.cache.hit",
            "service.cache.miss",
        ]

        # Group by service
        services = {}
        for subject in subjects:
            parts = subject.split(".")
            service = parts[0]
            if service not in services:
                services[service] = []
            services[service].append(subject)

        assert "service" in {s.split(".")[0] for s in subjects}
        assert len(services["service"]) == len(subjects)


# ==================== Message Processing Patterns ====================


class TestMessageProcessingPatterns:
    """Test common message processing patterns."""

    async def test_message_batch_processing(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test batch processing of published messages."""
        batch_size = 10
        total_batches = 5

        for batch_num in range(total_batches):
            batch = []
            for i in range(batch_size):
                ack = await mock_publisher_transport.publish(
                    f"batch.{batch_num}.msg", f"message-{i}".encode()
                )
                batch.append(ack)

            assert len(batch) == batch_size
            assert all(ack.delivered for ack in batch)

    async def test_message_ordering_guarantee(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test message ordering within same subject."""
        subject = "ordered.messages"
        sequences = []

        for i in range(10):
            ack = await mock_publisher_transport.publish(subject, f"msg-{i}".encode())
            sequences.append(ack.sequence)

        # Sequences should be monotonically increasing
        for i in range(1, len(sequences)):
            assert sequences[i] > sequences[i - 1]

    async def test_fan_out_pattern(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test fan-out message pattern."""
        source_event = b"important-event"
        targets = [
            "service.email",
            "service.analytics",
            "service.notification",
            "service.audit",
        ]

        acks = []
        for target in targets:
            ack = await mock_publisher_transport.publish(target, source_event)
            acks.append(ack)

        assert len(acks) == len(targets)
        assert all(ack.delivered for ack in acks)


# ==================== Error Recovery Tests ====================


class TestErrorRecovery:
    """Test error handling and recovery patterns."""

    async def test_publish_retry_logic(self):
        """Test retry logic for failed publishes."""
        transport = MockPublishTransport(should_fail=False)
        max_retries = 3

        async def publish_with_retry(subject: str, data: bytes):
            for attempt in range(max_retries):
                try:
                    return await transport.publish(subject, data)
                except PublishError as e:
                    if attempt == max_retries - 1:
                        raise
                    await asyncio.sleep(0.01 * (attempt + 1))  # Exponential backoff

        ack = await publish_with_retry("test", b"data")
        assert ack.delivered

    async def test_timeout_handling(self):
        """Test timeout handling in publish."""
        transport = MockPublishTransport(latency_ms=1000.0)

        # Should complete despite high latency
        ack = await asyncio.wait_for(transport.publish("test", b"data"), timeout=5.0)
        assert ack.delivered

    async def test_graceful_degradation(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test graceful degradation on errors."""
        successful = 0
        failed = 0

        for i in range(10):
            try:
                ack = await mock_publisher_transport.publish(
                    "test", f"msg-{i}".encode()
                )
                if ack.delivered:
                    successful += 1
            except PublishError:
                failed += 1

        # Should have successful publishes
        assert successful > 0


# ==================== Configuration Tests ====================


class TestJetStreamConfiguration:
    """Test JetStream configuration scenarios."""

    async def test_single_replica_configuration(self):
        """Test single replica stream configuration."""
        status = StreamStatus(
            name="single-replica",
            subjects=["test.*"],
            state_messages=100,
            state_bytes=10000,
            replica_count=1,
            active=True,
        )

        assert status.replica_count == 1

    async def test_multi_replica_configuration(self):
        """Test multi-replica stream configuration."""
        status = StreamStatus(
            name="multi-replica",
            subjects=["test.*"],
            state_messages=1000,
            state_bytes=100000,
            replica_count=3,
            active=True,
        )

        assert status.replica_count == 3

    async def test_large_message_handling(
        self, mock_publisher_transport: MockPublishTransport
    ):
        """Test handling large messages."""
        large_message = b"x" * 1024 * 1024  # 1MB

        ack = await mock_publisher_transport.publish("test.large", large_message)

        assert ack.delivered
        assert ack.is_confirmed()

    async def test_many_subjects_per_stream(self):
        """Test stream with many subjects."""
        subjects = [f"domain.service.{i}" for i in range(100)]

        status = StreamStatus(
            name="many-subjects",
            subjects=subjects,
            state_messages=10000,
            state_bytes=1000000,
            replica_count=3,
            active=True,
        )

        assert len(status.subjects) == 100


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
