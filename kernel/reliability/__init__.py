"""
Kernel Reliability Module (Phase 2C/3)

Provides durability and fault tolerance primitives:
- Durable Outbox: Write-before-send message durability
- Receiver Dedup: Prevent duplicate message processing
- Replay Engine: Safe restart and message recovery
- Ack Handling: Delivery confirmation tracking
"""

from .durable_outbox import (
    DurableOutbox,
    OutboxEntry,
    OutboxEntryState,
    get_outbox,
    reset_outbox,
)
from .receiver_dedup import (
    ReceiverDedupLog,
    DedupEntry,
    get_dedup_log,
)
from .ack_sender import (
    AckEnvelope,
    AckSender,
    create_ack_sender,
)
from .ack_listener import (
    AckListener,
    create_ack_listener,
)

__all__ = [
    "DurableOutbox",
    "OutboxEntry",
    "OutboxEntryState",
    "get_outbox",
    "reset_outbox",
    "ReceiverDedupLog",
    "DedupEntry",
    "get_dedup_log",
    "AckEnvelope",
    "AckSender",
    "create_ack_sender",
    "AckListener",
    "create_ack_listener",
]
