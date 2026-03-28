"""
HiveRuntime - Main orchestrator for distributed memory substrate.

Provides:
- Manages global memory state across nodes
- Coordinates between memory nodes
- Integrates with durability layer
- Singleton pattern for process-level access
"""

from typing import Dict, Optional, Any
from .memory_node import MemoryNode
from .cluster_coordinator import ClusterCoordinator
from .exceptions import HiveError


class HiveRuntime:
    """Main runtime for distributed memory substrate."""

    _instance: Optional["HiveRuntime"] = None

    def __init__(self, cluster_name: str = "default"):
        """
        Initialize hive runtime.

        Args:
            cluster_name: Name of the cluster
        """
        self.cluster_name = cluster_name
        self._nodes: Dict[str, MemoryNode] = {}
        self._coordinator = ClusterCoordinator(cluster_name)
        self._is_initialized = False

    @staticmethod
    def get_instance(cluster_name: str = "default") -> "HiveRuntime":
        """Get or create singleton instance."""
        if HiveRuntime._instance is None:
            HiveRuntime._instance = HiveRuntime(cluster_name)
        return HiveRuntime._instance

    @staticmethod
    def reset():
        """Reset singleton instance (for testing)."""
        HiveRuntime._instance = None

    def initialize(self):
        """Initialize the hive runtime."""
        if self._is_initialized:
            return
        self._is_initialized = True

    def get_stats(self) -> Dict[str, Any]:
        """Get runtime statistics."""
        return {
            "cluster_name": self.cluster_name,
            "is_initialized": self._is_initialized,
            "node_count": len(self._nodes),
        }
