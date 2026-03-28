"""
Hive events for memory substrate operations.

Event types:
- MemoryEvent: Base class for all memory events
- StateChangeEvent: When memory state is modified
- SnapshotEvent: When memory is snapshotted
- ReplicaEvent: When state is replicated across cluster
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4


@dataclass
class MemoryEvent:
    """Base class for memory substrate events."""

    event_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    node_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary."""
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp.isoformat(),
            "node_id": self.node_id,
            "event_type": self.__class__.__name__,
        }


@dataclass
class StateChangeEvent(MemoryEvent):
    """Emitted when memory state is changed (SET/DELETE)."""

    key: str = ""
    operation: str = ""  # "SET" or "DELETE"
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    ttl_seconds: Optional[int] = None
    outbox_entry_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        d = super().to_dict()
        d.update(
            {
                "key": self.key,
                "operation": self.operation,
                "old_value": self.old_value,
                "new_value": self.new_value,
                "ttl_seconds": self.ttl_seconds,
                "outbox_entry_id": self.outbox_entry_id,
            }
        )
        return d


@dataclass
class SnapshotEvent(MemoryEvent):
    """Emitted when memory state is snapshotted."""

    snapshot_id: str = field(default_factory=lambda: str(uuid4()))
    state_size: int = 0
    entry_count: int = 0
    compressed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        d = super().to_dict()
        d.update(
            {
                "snapshot_id": self.snapshot_id,
                "state_size": self.state_size,
                "entry_count": self.entry_count,
                "compressed": self.compressed,
            }
        )
        return d


@dataclass
class ReplicaEvent(MemoryEvent):
    """Emitted when state is replicated to other nodes."""

    replica_node_id: str = ""
    operation: str = ""  # "REPLICATE", "ACK", "NACK"
    state_changes: int = 0
    bytes_sent: int = 0
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        d = super().to_dict()
        d.update(
            {
                "replica_node_id": self.replica_node_id,
                "operation": self.operation,
                "state_changes": self.state_changes,
                "bytes_sent": self.bytes_sent,
                "latency_ms": self.latency_ms,
            }
        )
        return d
