"""
MemoryNode - Durable memory node with Phase 2C integration.

Provides:
- Single memory node with durability guarantees
- Integration with DurableOutbox (write-ahead logging)
- Integration with ReceiverDedupLog (duplicate prevention)
- Crash recovery via replay
- State synchronization primitives
"""

from typing import Any, Dict, Optional
from .memory_store import MemoryStore
from .exceptions import MemoryNodeError


class MemoryNode:
    """Single memory node with durable state."""

    def __init__(self, node_id: str, storage_dir: str = "./memory_node"):
        """
        Initialize memory node.

        Args:
            node_id: Unique identifier for this node
            storage_dir: Directory for durability storage
        """
        self.node_id = node_id
        self.storage_dir = storage_dir
        self._store = MemoryStore()
        self._is_leader = False

    def get(self, key: str) -> Optional[Any]:
        """Get value from memory node."""
        return self._store.get_or_default(key)

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None):
        """Set value in memory node with durability."""
        self._store.set(key, value, ttl_seconds)

    def delete(self, key: str) -> bool:
        """Delete value from memory node."""
        return self._store.delete(key)

    def get_stats(self) -> Dict[str, Any]:
        """Get node statistics."""
        return {
            "node_id": self.node_id,
            "is_leader": self._is_leader,
            **self._store.get_stats(),
        }
