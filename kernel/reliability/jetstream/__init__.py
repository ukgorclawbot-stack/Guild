"""
NATS JetStream Integration for Hive Reliability Runtime (Phase 3.2)

Provides cluster-wide message replication and native deduplication
on top of Phase 3.0's DurableOutbox.

Main Components:
- DurableSubjectManager: Stream lifecycle management
- JetStreamPublisher: Async publish with delivery confirmation
- ConsumerGroup: Native dedup via acknowledgment tracking
"""

from .subject_manager import (
    DurableSubjectManager,
    RetentionPolicy,
    StreamStatus,
    create_durable_subject_manager,
)

from .consumer import (
    ConsumerGroup,
    ConsumerGroupConfig,
    ConsumerMessage,
    ConsumerStatus,
    DeliveryPolicy,
    create_consumer_group,
)

__all__ = [
    "DurableSubjectManager",
    "RetentionPolicy",
    "StreamStatus",
    "create_durable_subject_manager",
    "ConsumerGroup",
    "ConsumerGroupConfig",
    "ConsumerMessage",
    "ConsumerStatus",
    "DeliveryPolicy",
    "create_consumer_group",
]
