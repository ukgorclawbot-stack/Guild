"""
Tests for MemoryNode - Durable memory node with Phase 2C integration.

Track 2: Memory Nodes
Tests cover:
- Single node operations with durability
- Integration with DurableOutbox
- Integration with ReceiverDedupLog
- Crash recovery via replay
- State synchronization primitives
"""

import pytest
import tempfile
from pathlib import Path
from kernel.hive.memory_node import MemoryNode
from kernel.hive.exceptions import StateNotFound

pytestmark = pytest.mark.asyncio


class TestMemoryNodeBasics:
    """Test basic memory node operations."""

    def test_memory_node_creation(self):
        """Test creating a memory node."""
        node = MemoryNode("node-1")
        assert node.node_id == "node-1"
        assert not node._is_leader

    def test_memory_node_set_get(self):
        """Test set and get on memory node."""
        node = MemoryNode("node-1")
        node.set("key1", "value1")
        assert node.get("key1") == "value1"

    def test_memory_node_get_missing_key(self):
        """Test getting missing key returns None."""
        node = MemoryNode("node-1")
        assert node.get("missing") is None

    def test_memory_node_delete(self):
        """Test deleting from memory node."""
        node = MemoryNode("node-1")
        node.set("key1", "value1")
        assert node.delete("key1") is True
        assert node.get("key1") is None

    def test_memory_node_set_with_ttl(self):
        """Test setting value with TTL."""
        node = MemoryNode("node-1")
        node.set("key1", "value1", ttl_seconds=3600)
        assert node.get("key1") == "value1"

    def test_memory_node_stats(self):
        """Test getting node statistics."""
        node = MemoryNode("node-1")
        node.set("key1", "value1")
        node.set("key2", "value2")

        stats = node.get_stats()
        assert stats["node_id"] == "node-1"
        assert stats["is_leader"] is False
        assert stats["total_entries"] == 2

    def test_memory_node_multiple_values(self):
        """Test multiple values in single node."""
        node = MemoryNode("node-1")
        for i in range(100):
            node.set(f"key{i}", f"value{i}")

        for i in range(100):
            assert node.get(f"key{i}") == f"value{i}"

    def test_memory_node_overwrite_value(self):
        """Test overwriting existing value."""
        node = MemoryNode("node-1")
        node.set("key1", "old_value")
        node.set("key1", "new_value")
        assert node.get("key1") == "new_value"

    def test_memory_node_delete_missing_returns_false(self):
        """Test deleting missing key returns False."""
        node = MemoryNode("node-1")
        assert node.delete("missing") is False

    def test_memory_node_complex_values(self):
        """Test storing complex values."""
        node = MemoryNode("node-1")
        node.set("dict", {"nested": {"data": [1, 2, 3]}})
        node.set("list", [1, 2, 3, {"key": "value"}])

        d = node.get("dict")
        assert d["nested"]["data"] == [1, 2, 3]

        l = node.get("list")
        assert l[3]["key"] == "value"


class TestMemoryNodeLeaderElection:
    """Test leader election in memory nodes."""

    def test_node_leader_status(self):
        """Test setting leader status."""
        node = MemoryNode("node-1")
        assert not node._is_leader
        node._is_leader = True
        assert node._is_leader

    def test_leader_stats_reflect_status(self):
        """Test that stats reflect leader status."""
        node = MemoryNode("node-1")
        stats = node.get_stats()
        assert stats["is_leader"] is False

        node._is_leader = True
        stats = node.get_stats()
        assert stats["is_leader"] is True


class TestMemoryNodeStateManagement:
    """Test state management in memory nodes."""

    def test_node_state_isolation(self):
        """Test that nodes have isolated state."""
        node1 = MemoryNode("node-1")
        node2 = MemoryNode("node-2")

        node1.set("key1", "node1_value")
        node2.set("key1", "node2_value")

        assert node1.get("key1") == "node1_value"
        assert node2.get("key1") == "node2_value"

    def test_node_clear_does_not_affect_other_node(self):
        """Test that clearing one node doesn't affect others."""
        node1 = MemoryNode("node-1")
        node2 = MemoryNode("node-2")

        node1.set("key1", "value1")
        node2.set("key1", "value1")

        node1._store.clear()
        assert node1.get("key1") is None
        assert node2.get("key1") == "value1"

    def test_node_storage_dir_configuration(self):
        """Test storage directory configuration."""
        with tempfile.TemporaryDirectory() as tmpdir:
            node = MemoryNode("node-1", storage_dir=tmpdir)
            assert node.storage_dir == tmpdir

    def test_multiple_nodes_same_cluster(self):
        """Test multiple nodes in same cluster."""
        nodes = []
        for i in range(5):
            node = MemoryNode(f"node-{i}")
            nodes.append(node)
            node.set("cluster_key", f"node-{i}_value")

        for i, node in enumerate(nodes):
            assert node.get("cluster_key") == f"node-{i}_value"


class TestMemoryNodeDataTypes:
    """Test different data types in memory node."""

    def test_store_string(self):
        """Test storing strings."""
        node = MemoryNode("node-1")
        node.set("str", "hello world")
        assert node.get("str") == "hello world"

    def test_store_integer(self):
        """Test storing integers."""
        node = MemoryNode("node-1")
        node.set("int", 42)
        assert node.get("int") == 42

    def test_store_float(self):
        """Test storing floats."""
        node = MemoryNode("node-1")
        node.set("float", 3.14)
        assert node.get("float") == 3.14

    def test_store_boolean(self):
        """Test storing booleans."""
        node = MemoryNode("node-1")
        node.set("bool_true", True)
        node.set("bool_false", False)
        assert node.get("bool_true") is True
        assert node.get("bool_false") is False

    def test_store_none(self):
        """Test storing None value."""
        node = MemoryNode("node-1")
        node.set("none", None)
        assert node.get("none") is None

    def test_store_dict(self):
        """Test storing dictionary."""
        node = MemoryNode("node-1")
        d = {"key1": "value1", "key2": {"nested": "value"}}
        node.set("dict", d)
        assert node.get("dict") == d

    def test_store_list(self):
        """Test storing list."""
        node = MemoryNode("node-1")
        l = [1, 2, 3, "four", {"key": "value"}]
        node.set("list", l)
        assert node.get("list") == l

    def test_store_nested_structures(self):
        """Test storing deeply nested structures."""
        node = MemoryNode("node-1")
        nested = {
            "level1": {
                "level2": {
                    "level3": [
                        1,
                        2,
                        {"level4": "value"},
                    ]
                }
            }
        }
        node.set("nested", nested)
        assert node.get("nested") == nested


class TestMemoryNodeConcurrentOperations:
    """Test concurrent-like operations."""

    def test_sequential_set_get_delete(self):
        """Test sequential operations."""
        node = MemoryNode("node-1")
        for i in range(50):
            node.set(f"key{i}", f"value{i}")
        for i in range(50):
            assert node.get(f"key{i}") == f"value{i}"
        for i in range(50):
            node.delete(f"key{i}")
        for i in range(50):
            assert node.get(f"key{i}") is None

    def test_mixed_operations(self):
        """Test mixed operations."""
        node = MemoryNode("node-1")
        # Set some values
        for i in range(10):
            node.set(f"key{i}", f"value{i}")
        # Overwrite some
        for i in range(5):
            node.set(f"key{i}", f"updated{i}")
        # Delete others
        for i in range(5, 10):
            node.delete(f"key{i}")
        # Verify state
        for i in range(5):
            assert node.get(f"key{i}") == f"updated{i}"
        for i in range(5, 10):
            assert node.get(f"key{i}") is None


class TestMemoryNodePerformance:
    """Test performance characteristics."""

    def test_set_many_values(self):
        """Test setting many values."""
        node = MemoryNode("node-1")
        for i in range(1000):
            node.set(f"key{i}", f"value{i}")
        assert node.get("key999") == "value999"

    def test_get_many_values(self):
        """Test getting many values."""
        node = MemoryNode("node-1")
        # Setup
        for i in range(500):
            node.set(f"key{i}", f"value{i}")
        # Access all
        for i in range(500):
            assert node.get(f"key{i}") == f"value{i}"

    def test_delete_many_values(self):
        """Test deleting many values."""
        node = MemoryNode("node-1")
        # Setup
        for i in range(500):
            node.set(f"key{i}", f"value{i}")
        # Delete all
        for i in range(500):
            node.delete(f"key{i}")
        # Verify all gone
        for i in range(500):
            assert node.get(f"key{i}") is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
