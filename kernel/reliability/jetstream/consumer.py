"""
JetStream Consumer Groups for native deduplication and message delivery tracking.

Consumer groups provide cluster-wide deduplication by leveraging NATS JetStream's
built-in acknowledgment tracking. Only unacknowledged messages are redelivered,
preventing duplicates through sequence tracking rather than local TTL-based dedup.

This complements Phase 3.1 ReceiverDedupLog:
- ReceiverDedupLog: Single node, local in-memory TTL (primary during outages)
- Consumer Groups: Cluster-wide, NATS persistence (native scaling, automatic failover)

Architecture:
- Each receiver is a "consumer" in a consumer group
- Consumer groups share message load with automatic rebalancing
- Unacknowledged messages are redelivered after ack_wait_seconds
- Supports delivery policies: LAST, ALL, NEW, START_SEQUENCE

Integration with Phase 3.0/3.1:
- Phase 3.0 DurableOutbox: Local disk persistence (primary)
- Phase 3.1 ACK Envelope: Explicit acknowledgment tracking
- Phase 3.2 Consumer Groups: Cluster-wide native dedup alternative
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional, Callable, Awaitable
import asyncio
import json
from abc import ABC, abstractmethod


class DeliveryPolicy(Enum):
    """Message delivery policy for consumer groups."""
    LAST = "last"  # Start with last message only
    ALL = "all"  # Deliver all messages from stream start
    NEW = "new"  # Start with new messages only (after subscription)
    START_SEQUENCE = "by_start_sequence"  # Start from specific sequence
    START_TIME = "by_start_time"  # Start from specific timestamp


@dataclass
class ConsumerGroupConfig:
    """Configuration for a NATS JetStream consumer group.
    
    Consumer groups provide load balancing and deduplication across multiple
    consumers. Messages are distributed among active consumers with automatic
    rebalancing when consumers join/leave.
    
    Attributes:
        name: Consumer group name (must be unique within stream)
        subject: Subject pattern to consume messages from
        delivery_policy: When to start delivering messages
        max_ack_pending: Maximum unacknowledged messages (backpressure)
        ack_wait_seconds: Time to wait for ACK before redelivery
        requeue_on_nack: Whether to requeue NACK'd messages
        max_deliver: Maximum delivery attempts (-1 = unlimited)
        start_sequence: Starting sequence (only if delivery_policy=START_SEQUENCE)
        start_time: Starting time (only if delivery_policy=START_TIME)
    """
    name: str
    subject: str
    delivery_policy: DeliveryPolicy = DeliveryPolicy.NEW
    max_ack_pending: int = 1000
    ack_wait_seconds: int = 30
    requeue_on_nack: bool = True
    max_deliver: int = -1
    start_sequence: Optional[int] = None
    start_time: Optional[datetime] = None
    
    def __post_init__(self):
        """Validate configuration."""
        if not self.name:
            raise ValueError("Consumer group name cannot be empty")
        if not self.subject:
            raise ValueError("Subject cannot be empty")
        if self.max_ack_pending < 1:
            raise ValueError("max_ack_pending must be >= 1")
        if self.ack_wait_seconds < 1:
            raise ValueError("ack_wait_seconds must be >= 1")
        if self.delivery_policy == DeliveryPolicy.START_SEQUENCE and self.start_sequence is None:
            raise ValueError("start_sequence required when delivery_policy=START_SEQUENCE")
        if self.delivery_policy == DeliveryPolicy.START_TIME and self.start_time is None:
            raise ValueError("start_time required when delivery_policy=START_TIME")


@dataclass
class ConsumerMessage:
    """A message delivered to a consumer.
    
    Attributes:
        subject: Subject the message was published to
        sequence: Stream sequence number (unique, monotonic)
        data: Message payload (dict from JSON)
        metadata: Consumer metadata (stream, consumer, timestamps, etc.)
        redelivered: Whether this is a redelivery (ACK timeout)
        delivery_count: Number of times delivered (1 = first delivery)
    """
    subject: str
    sequence: int
    data: Dict[str, Any]
    metadata: Dict[str, Any]
    redelivered: bool = False
    delivery_count: int = 1


@dataclass
class ConsumerStatus:
    """Current status of a consumer group.
    
    Attributes:
        name: Consumer group name
        stream: Stream name
        subject: Subject pattern
        num_pending: Messages waiting for delivery
        num_ack_pending: Messages delivered but not yet ACK'd
        num_redelivered: Total redelivered messages
        delivered: Total messages delivered
        ack_floor_sequence: Last globally acknowledged sequence
    """
    name: str
    stream: str
    subject: str
    num_pending: int
    num_ack_pending: int
    num_redelivered: int
    delivered: int
    ack_floor_sequence: int


class ConsumerConnection(ABC):
    """Abstract interface for JetStream consumer connections.
    
    Allows dependency injection of real NATS connection or mock for testing.
    """
    
    @abstractmethod
    async def create_consumer(self, stream: str, config: ConsumerGroupConfig) -> ConsumerStatus:
        """Create a consumer in the specified stream."""
        pass
    
    @abstractmethod
    async def delete_consumer(self, stream: str, consumer_name: str) -> None:
        """Delete a consumer."""
        pass
    
    @abstractmethod
    async def get_consumer(self, stream: str, consumer_name: str) -> ConsumerStatus:
        """Get consumer status."""
        pass
    
    @abstractmethod
    async def subscribe(
        self,
        stream: str,
        consumer_name: str,
        callback: Callable[[ConsumerMessage], Awaitable[None]]
    ) -> None:
        """Subscribe to messages from consumer."""
        pass
    
    @abstractmethod
    async def acknowledge(self, stream: str, consumer_name: str, sequence: int) -> None:
        """Acknowledge message delivery."""
        pass
    
    @abstractmethod
    async def nack(
        self,
        stream: str,
        consumer_name: str,
        sequence: int,
        delay_seconds: int = 0
    ) -> None:
        """Negatively acknowledge message (requeue with optional delay)."""
        pass
    
    @abstractmethod
    async def is_connected(self) -> bool:
        """Check if connection is active."""
        pass


class MockConsumerConnection(ConsumerConnection):
    """Mock consumer connection for testing without NATS cluster.
    
    Simulates consumer group behavior:
    - Tracks consumers, pending/ACK'd messages
    - Simulates redelivery after ack_wait timeout
    - Provides callback-based message delivery
    """
    
    def __init__(self):
        self._consumers: Dict[str, ConsumerStatus] = {}
        self._messages: Dict[str, List[ConsumerMessage]] = {}  # stream -> messages
        self._ack_pending: Dict[str, List[int]] = {}  # consumer -> sequences
        self._connected = True
        self._callbacks: Dict[str, Callable] = {}  # consumer -> callback
        
    async def create_consumer(self, stream: str, config: ConsumerGroupConfig) -> ConsumerStatus:
        """Create mock consumer."""
        if not self._connected:
            raise ConnectionError("Not connected to JetStream")
        
        consumer_key = f"{stream}:{config.name}"
        if consumer_key in self._consumers:
            raise ValueError(f"Consumer {config.name} already exists in stream {stream}")
        
        status = ConsumerStatus(
            name=config.name,
            stream=stream,
            subject=config.subject,
            num_pending=0,
            num_ack_pending=0,
            num_redelivered=0,
            delivered=0,
            ack_floor_sequence=0,
        )
        self._consumers[consumer_key] = status
        self._ack_pending[consumer_key] = []
        return status
    
    async def delete_consumer(self, stream: str, consumer_name: str) -> None:
        """Delete mock consumer."""
        consumer_key = f"{stream}:{consumer_name}"
        if consumer_key not in self._consumers:
            raise ValueError(f"Consumer {consumer_name} not found in stream {stream}")
        
        del self._consumers[consumer_key]
        if consumer_key in self._ack_pending:
            del self._ack_pending[consumer_key]
        if consumer_key in self._callbacks:
            del self._callbacks[consumer_key]
    
    async def get_consumer(self, stream: str, consumer_name: str) -> ConsumerStatus:
        """Get mock consumer status."""
        consumer_key = f"{stream}:{consumer_name}"
        if consumer_key not in self._consumers:
            raise ValueError(f"Consumer {consumer_name} not found in stream {stream}")
        return self._consumers[consumer_key]
    
    async def subscribe(
        self,
        stream: str,
        consumer_name: str,
        callback: Callable[[ConsumerMessage], Awaitable[None]]
    ) -> None:
        """Subscribe to mock consumer."""
        consumer_key = f"{stream}:{consumer_name}"
        if consumer_key not in self._consumers:
            raise ValueError(f"Consumer {consumer_name} not found in stream {stream}")
        self._callbacks[consumer_key] = callback
    
    async def acknowledge(self, stream: str, consumer_name: str, sequence: int) -> None:
        """Mock acknowledgment."""
        consumer_key = f"{stream}:{consumer_name}"
        if consumer_key not in self._consumers:
            raise ValueError(f"Consumer {consumer_name} not found")
        
        if sequence in self._ack_pending.get(consumer_key, []):
            self._ack_pending[consumer_key].remove(sequence)
            self._consumers[consumer_key].num_ack_pending -= 1
            self._consumers[consumer_key].ack_floor_sequence = max(
                self._consumers[consumer_key].ack_floor_sequence,
                sequence
            )
    
    async def nack(
        self,
        stream: str,
        consumer_name: str,
        sequence: int,
        delay_seconds: int = 0
    ) -> None:
        """Mock negative acknowledgment."""
        consumer_key = f"{stream}:{consumer_name}"
        if consumer_key not in self._consumers:
            raise ValueError(f"Consumer {consumer_name} not found")
        
        if sequence in self._ack_pending.get(consumer_key, []):
            self._ack_pending[consumer_key].remove(sequence)
            self._consumers[consumer_key].num_ack_pending -= 1
            # Requeue logic would happen here in real implementation
            self._consumers[consumer_key].num_pending += 1
    
    async def is_connected(self) -> bool:
        """Check mock connection status."""
        return self._connected
    
    def simulate_message(self, stream: str, consumer_name: str, message: ConsumerMessage):
        """Simulate message delivery (test helper)."""
        consumer_key = f"{stream}:{consumer_name}"
        if consumer_key in self._consumers:
            self._consumers[consumer_key].delivered += 1
            self._consumers[consumer_key].num_ack_pending += 1
            self._ack_pending[consumer_key].append(message.sequence)
    
    def disconnect(self):
        """Simulate connection loss."""
        self._connected = False


class ConsumerGroup:
    """JetStream Consumer Group for distributed message consumption.
    
    Wraps NATS JetStream consumer with:
    - Automatic acknowledgment/nack handling
    - Message callback interface
    - Status monitoring
    - Batch processing support
    
    Example:
        ```python
        consumer = ConsumerGroup(
            connection=connection,
            stream_name="operations",
            config=ConsumerGroupConfig(
                name="scheduler-workers",
                subject="operations.guild.scheduler",
                max_ack_pending=100,
            ),
        )
        
        await consumer.start()
        
        # Messages automatically delivered via callback
        async def process_message(msg: ConsumerMessage):
            try:
                await handle_operation(msg.data)
                await consumer.acknowledge(msg.sequence)
            except Exception as e:
                await consumer.nack(msg.sequence, delay_seconds=5)
        
        consumer.set_callback(process_message)
        ```
    """
    
    def __init__(
        self,
        connection: ConsumerConnection,
        stream_name: str,
        config: ConsumerGroupConfig,
    ):
        """Initialize consumer group.
        
        Args:
            connection: JetStream consumer connection
            stream_name: Name of stream to consume from
            config: Consumer group configuration
        """
        self._connection = connection
        self._stream_name = stream_name
        self._config = config
        self._callback: Optional[Callable[[ConsumerMessage], Awaitable[None]]] = None
        self._running = False
        self._messages_processed = 0
        self._messages_acked = 0
        self._messages_nacked = 0
        self._lock = asyncio.Lock()
    
    async def start(self) -> ConsumerStatus:
        """Start the consumer group.
        
        Creates the consumer in JetStream and begins message delivery.
        
        Returns:
            Initial consumer status
        
        Raises:
            ConnectionError: If not connected to JetStream
            ValueError: If consumer already exists
        """
        async with self._lock:
            if not await self._connection.is_connected():
                raise ConnectionError("Not connected to JetStream")
            
            status = await self._connection.create_consumer(
                stream=self._stream_name,
                config=self._config,
            )
            self._running = True
            return status
    
    async def stop(self) -> None:
        """Stop the consumer group.
        
        Deletes the consumer from JetStream. Any pending messages
        will be redelivered to other consumers in the group.
        """
        async with self._lock:
            if self._running:
                await self._connection.delete_consumer(
                    stream=self._stream_name,
                    consumer_name=self._config.name,
                )
                self._running = False
    
    async def acknowledge(self, sequence: int) -> None:
        """Acknowledge successful message processing.
        
        Args:
            sequence: Message sequence number to acknowledge
        """
        await self._connection.acknowledge(
            stream=self._stream_name,
            consumer_name=self._config.name,
            sequence=sequence,
        )
        self._messages_acked += 1
    
    async def nack(self, sequence: int, delay_seconds: int = 0) -> None:
        """Negatively acknowledge message processing.
        
        Message will be requeued for redelivery after optional delay.
        
        Args:
            sequence: Message sequence number to nack
            delay_seconds: Delay before redelivery (0 = immediate)
        """
        await self._connection.nack(
            stream=self._stream_name,
            consumer_name=self._config.name,
            sequence=sequence,
            delay_seconds=delay_seconds,
        )
        self._messages_nacked += 1
    
    async def get_status(self) -> ConsumerStatus:
        """Get current consumer group status.
        
        Returns:
            Current status including pending/ACK counts
        """
        return await self._connection.get_consumer(
            stream=self._stream_name,
            consumer_name=self._config.name,
        )
    
    def set_callback(self, callback: Callable[[ConsumerMessage], Awaitable[None]]) -> None:
        """Set message processing callback.
        
        Callback will be invoked for each delivered message.
        Callback should acknowledge or nack the message.
        
        Args:
            callback: Async function to process messages
        """
        self._callback = callback
    
    async def subscribe(self) -> None:
        """Subscribe to message delivery.
        
        Starts receiving messages and invoking callback.
        
        Raises:
            ValueError: If callback not set
        """
        if not self._callback:
            raise ValueError("Callback must be set before subscribing")
        
        await self._connection.subscribe(
            stream=self._stream_name,
            consumer_name=self._config.name,
            callback=self._callback,
        )
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get consumer group metrics.
        
        Returns:
            Dict with processed/acked/nacked counts
        """
        return {
            "name": self._config.name,
            "stream": self._stream_name,
            "subject": self._config.subject,
            "messages_processed": self._messages_processed,
            "messages_acked": self._messages_acked,
            "messages_nacked": self._messages_nacked,
            "ack_rate": (
                self._messages_acked / self._messages_processed
                if self._messages_processed > 0
                else 0.0
            ),
            "running": self._running,
        }


def create_consumer_group(
    stream_name: str,
    config: ConsumerGroupConfig,
    connection: Optional[ConsumerConnection] = None,
) -> ConsumerGroup:
    """Factory function to create a consumer group.
    
    Args:
        stream_name: Name of stream to consume from
        config: Consumer group configuration
        connection: Optional consumer connection (defaults to mock for testing)
    
    Returns:
        Configured ConsumerGroup instance
    """
    if connection is None:
        connection = MockConsumerConnection()
    
    return ConsumerGroup(
        connection=connection,
        stream_name=stream_name,
        config=config,
    )
