"""
Tests for JetStream Consumer Groups (Phase 3.2.4)

Verifies:
- Consumer group creation and configuration
- Message acknowledgment and nack handling
- Consumer status tracking
- Callback-based message delivery
- Error handling and edge cases
"""

import pytest
from datetime import datetime, timedelta
from typing import List
import asyncio

from kernel.reliability.jetstream.consumer import (
    ConsumerGroup,
    ConsumerGroupConfig,
    ConsumerMessage,
    ConsumerStatus,
    DeliveryPolicy,
    MockConsumerConnection,
    create_consumer_group,
)


@pytest.fixture
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def connection():
    """Create mock consumer connection."""
    return MockConsumerConnection()


@pytest.fixture
def basic_config():
    """Create basic consumer config."""
    return ConsumerGroupConfig(
        name="test-consumer",
        subject="test.subject",
    )


@pytest.fixture
def consumer(connection, basic_config):
    """Create consumer group instance."""
    return ConsumerGroup(
        connection=connection,
        stream_name="test-stream",
        config=basic_config,
    )


# ============================================================================
# CONSUMER GROUP CREATION & CONFIGURATION
# ============================================================================

@pytest.mark.asyncio
async def test_create_consumer_basic(consumer):
    """Test basic consumer group creation."""
    status = await consumer.start()
    
    assert status.name == "test-consumer"
    assert status.stream == "test-stream"
    assert status.subject == "test.subject"
    assert status.num_pending == 0
    assert status.num_ack_pending == 0


@pytest.mark.asyncio
async def test_create_consumer_custom_config(connection):
    """Test consumer with custom configuration."""
    config = ConsumerGroupConfig(
        name="custom-consumer",
        subject="operations.*",
        delivery_policy=DeliveryPolicy.ALL,
        max_ack_pending=500,
        ack_wait_seconds=60,
        requeue_on_nack=False,
    )
    
    consumer = ConsumerGroup(
        connection=connection,
        stream_name="ops-stream",
        config=config,
    )
    
    status = await consumer.start()
    assert status.name == "custom-consumer"
    assert status.subject == "operations.*"


@pytest.mark.asyncio
async def test_consumer_config_validation():
    """Test consumer config validation."""
    # Empty name
    with pytest.raises(ValueError, match="name cannot be empty"):
        ConsumerGroupConfig(name="", subject="test")
    
    # Empty subject
    with pytest.raises(ValueError, match="Subject cannot be empty"):
        ConsumerGroupConfig(name="test", subject="")
    
    # Invalid max_ack_pending
    with pytest.raises(ValueError, match="max_ack_pending must be >= 1"):
        ConsumerGroupConfig(name="test", subject="test", max_ack_pending=0)
    
    # Invalid ack_wait_seconds
    with pytest.raises(ValueError, match="ack_wait_seconds must be >= 1"):
        ConsumerGroupConfig(name="test", subject="test", ack_wait_seconds=0)


@pytest.mark.asyncio
async def test_consumer_start_sequence_policy(connection):
    """Test START_SEQUENCE delivery policy."""
    config = ConsumerGroupConfig(
        name="seq-consumer",
        subject="test",
        delivery_policy=DeliveryPolicy.START_SEQUENCE,
        start_sequence=100,
    )
    
    consumer = ConsumerGroup(connection, "test-stream", config)
    status = await consumer.start()
    assert status.name == "seq-consumer"


@pytest.mark.asyncio
async def test_consumer_start_sequence_requires_sequence():
    """Test START_SEQUENCE requires start_sequence."""
    with pytest.raises(ValueError, match="start_sequence required"):
        ConsumerGroupConfig(
            name="test",
            subject="test",
            delivery_policy=DeliveryPolicy.START_SEQUENCE,
        )


@pytest.mark.asyncio
async def test_consumer_duplicate_creation(connection, basic_config):
    """Test duplicate consumer creation fails."""
    consumer1 = ConsumerGroup(connection, "test-stream", basic_config)
    await consumer1.start()
    
    consumer2 = ConsumerGroup(connection, "test-stream", basic_config)
    with pytest.raises(ValueError, match="already exists"):
        await consumer2.start()


# ============================================================================
# MESSAGE ACKNOWLEDGMENT
# ============================================================================

@pytest.mark.asyncio
async def test_acknowledge_message(consumer, connection):
    """Test message acknowledgment."""
    await consumer.start()
    
    # Simulate message delivery
    msg = ConsumerMessage(
        subject="test.subject",
        sequence=1,
        data={"key": "value"},
        metadata={},
    )
    connection.simulate_message("test-stream", "test-consumer", msg)
    
    # Acknowledge
    await consumer.acknowledge(sequence=1)
    
    # Verify ACK'd
    status = await consumer.get_status()
    assert status.num_ack_pending == 0
    assert status.ack_floor_sequence == 1


@pytest.mark.asyncio
async def test_acknowledge_multiple_messages(consumer, connection):
    """Test acknowledging multiple messages."""
    await consumer.start()
    
    # Simulate 3 messages
    for seq in [1, 2, 3]:
        msg = ConsumerMessage(
            subject="test.subject",
            sequence=seq,
            data={"seq": seq},
            metadata={},
        )
        connection.simulate_message("test-stream", "test-consumer", msg)
    
    status = await consumer.get_status()
    assert status.num_ack_pending == 3
    
    # ACK all
    for seq in [1, 2, 3]:
        await consumer.acknowledge(seq)
    
    status = await consumer.get_status()
    assert status.num_ack_pending == 0
    assert status.ack_floor_sequence == 3


@pytest.mark.asyncio
async def test_nack_message(consumer, connection):
    """Test message negative acknowledgment."""
    await consumer.start()
    
    msg = ConsumerMessage(
        subject="test.subject",
        sequence=1,
        data={"key": "value"},
        metadata={},
    )
    connection.simulate_message("test-stream", "test-consumer", msg)
    
    # NACK
    await consumer.nack(sequence=1)
    
    status = await consumer.get_status()
    assert status.num_ack_pending == 0  # Removed from pending
    assert status.num_pending == 1  # Requeued


@pytest.mark.asyncio
async def test_nack_with_delay(consumer, connection):
    """Test NACK with redelivery delay."""
    await consumer.start()
    
    msg = ConsumerMessage(
        subject="test.subject",
        sequence=1,
        data={"key": "value"},
        metadata={},
    )
    connection.simulate_message("test-stream", "test-consumer", msg)
    
    # NACK with 5 second delay
    await consumer.nack(sequence=1, delay_seconds=5)
    
    status = await consumer.get_status()
    assert status.num_pending == 1


# ============================================================================
# CONSUMER STATUS & METRICS
# ============================================================================

@pytest.mark.asyncio
async def test_get_consumer_status(consumer):
    """Test getting consumer status."""
    await consumer.start()
    
    status = await consumer.get_status()
    assert isinstance(status, ConsumerStatus)
    assert status.name == "test-consumer"
    assert status.stream == "test-stream"


@pytest.mark.asyncio
async def test_consumer_metrics(consumer, connection):
    """Test consumer metrics tracking."""
    await consumer.start()
    
    # Initial metrics
    metrics = consumer.get_metrics()
    assert metrics["messages_processed"] == 0
    assert metrics["messages_acked"] == 0
    assert metrics["messages_nacked"] == 0
    assert metrics["running"] is True
    
    # Simulate message and ACK
    msg = ConsumerMessage(
        subject="test.subject",
        sequence=1,
        data={},
        metadata={},
    )
    connection.simulate_message("test-stream", "test-consumer", msg)
    await consumer.acknowledge(1)
    
    metrics = consumer.get_metrics()
    assert metrics["messages_acked"] == 1


@pytest.mark.asyncio
async def test_consumer_stop(consumer):
    """Test stopping consumer."""
    await consumer.start()
    
    metrics = consumer.get_metrics()
    assert metrics["running"] is True
    
    await consumer.stop()
    
    metrics = consumer.get_metrics()
    assert metrics["running"] is False


@pytest.mark.asyncio
async def test_consumer_nonexistent_status(connection, basic_config):
    """Test getting status of nonexistent consumer."""
    consumer = ConsumerGroup(connection, "test-stream", basic_config)
    
    with pytest.raises(ValueError, match="not found"):
        await consumer.get_status()


# ============================================================================
# CALLBACK & MESSAGE DELIVERY
# ============================================================================

@pytest.mark.asyncio
async def test_set_callback(consumer):
    """Test setting message callback."""
    received_messages = []
    
    async def callback(msg: ConsumerMessage):
        received_messages.append(msg)
    
    consumer.set_callback(callback)
    # Callback set successfully


@pytest.mark.asyncio
async def test_subscribe_without_callback(consumer):
    """Test subscribing without callback fails."""
    await consumer.start()
    
    with pytest.raises(ValueError, match="Callback must be set"):
        await consumer.subscribe()


@pytest.mark.asyncio
async def test_subscribe_with_callback(consumer, connection):
    """Test subscribing with callback."""
    await consumer.start()
    
    received_messages = []
    
    async def callback(msg: ConsumerMessage):
        received_messages.append(msg)
    
    consumer.set_callback(callback)
    await consumer.subscribe()
    # Subscription successful


# ============================================================================
# CONNECTION ERRORS
# ============================================================================

@pytest.mark.asyncio
async def test_start_consumer_disconnected(connection, basic_config):
    """Test starting consumer when disconnected."""
    connection.disconnect()
    
    consumer = ConsumerGroup(connection, "test-stream", basic_config)
    
    with pytest.raises(ConnectionError, match="Not connected"):
        await consumer.start()


# ============================================================================
# FACTORY FUNCTION
# ============================================================================

def test_create_consumer_group_factory():
    """Test factory function creates consumer group."""
    config = ConsumerGroupConfig(name="test", subject="test.subject")
    
    consumer = create_consumer_group(
        stream_name="test-stream",
        config=config,
    )
    
    assert isinstance(consumer, ConsumerGroup)
    assert consumer._stream_name == "test-stream"
    assert consumer._config.name == "test"


def test_create_consumer_group_with_connection():
    """Test factory with custom connection."""
    config = ConsumerGroupConfig(name="test", subject="test.subject")
    connection = MockConsumerConnection()
    
    consumer = create_consumer_group(
        stream_name="test-stream",
        config=config,
        connection=connection,
    )
    
    assert consumer._connection is connection


# ============================================================================
# CONSUMER MESSAGE DATACLASS
# ============================================================================

def test_consumer_message_structure():
    """Test ConsumerMessage dataclass."""
    msg = ConsumerMessage(
        subject="test.subject",
        sequence=42,
        data={"key": "value"},
        metadata={"stream": "test-stream"},
        redelivered=True,
        delivery_count=2,
    )
    
    assert msg.subject == "test.subject"
    assert msg.sequence == 42
    assert msg.data == {"key": "value"}
    assert msg.redelivered is True
    assert msg.delivery_count == 2


def test_consumer_message_defaults():
    """Test ConsumerMessage default values."""
    msg = ConsumerMessage(
        subject="test",
        sequence=1,
        data={},
        metadata={},
    )
    
    assert msg.redelivered is False
    assert msg.delivery_count == 1


# ============================================================================
# DELIVERY POLICY ENUM
# ============================================================================

def test_delivery_policy_values():
    """Test DeliveryPolicy enum values."""
    assert DeliveryPolicy.LAST.value == "last"
    assert DeliveryPolicy.ALL.value == "all"
    assert DeliveryPolicy.NEW.value == "new"
    assert DeliveryPolicy.START_SEQUENCE.value == "by_start_sequence"
    assert DeliveryPolicy.START_TIME.value == "by_start_time"
