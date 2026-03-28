"""
Hive - Distributed Memory Substrate with Durability Foundation

Phase 3 implementation providing:
- In-process memory storage (MemoryStore)
- Durable memory nodes (MemoryNode)
- Multi-node coordination (ClusterCoordinator)
- Integration with Phase 2C durability layer
"""

from .memory_store import MemoryStore, MemorySnapshot
from .memory_node import MemoryNode
from .cluster_coordinator import ClusterCoordinator
from .hive_runtime import HiveRuntime
from .events import (
    MemoryEvent,
    StateChangeEvent,
    SnapshotEvent,
    ReplicaEvent,
)
from .exceptions import (
    HiveError,
    MemoryNodeError,
    ConsistencyError,
    ClusterError,
)

__all__ = [
    "MemoryStore",
    "MemorySnapshot",
    "MemoryNode",
    "ClusterCoordinator",
    "HiveRuntime",
    "MemoryEvent",
    "StateChangeEvent",
    "SnapshotEvent",
    "ReplicaEvent",
    "HiveError",
    "MemoryNodeError",
    "ConsistencyError",
    "ClusterError",
]
