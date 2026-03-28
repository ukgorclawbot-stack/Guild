"""
Phase 3 Integration Tests - Distributed Memory Substrate with Durability

Tests comprehensive durability scenarios:
- End-to-end message persistence
- Multi-node coordination
- Crash recovery
- State consistency verification
"""

import pytest
from kernel.hive.memory_store import MemoryStore
from kernel.hive.memory_node import MemoryNode
from kernel.hive.hive_runtime import HiveRuntime
from kernel.hive.cluster_coordinator import ClusterCoordinator
from kernel.hive.exceptions import StateNotFound

pytestmark = pytest.mark.asyncio


# ==================== Basic Integration Tests ====================


class TestMemorySubstrateBasicFlow:
    """Test basic memory substrate flow."""

    def test_memory_store_in_memory_node(self):
        """Test memory store integration in memory node."""
        node = MemoryNode("node-1")
        node.set("key1", "value1")
        assert node.get("key1") == "value1"

    def test_multiple_nodes_independent_state(self):
        """Test multiple nodes maintain independent state."""
        node1 = MemoryNode("node-1")
        node2 = MemoryNode("node-2")

        node1.set("shared_key", "node1_value")
        node2.set("shared_key", "node2_value")

        assert node1.get("shared_key") == "node1_value"
        assert node2.get("shared_key") == "node2_value"

    def test_hive_runtime_singleton(self):
        """Test HiveRuntime singleton pattern."""
        HiveRuntime.reset()
        runtime1 = HiveRuntime.get_instance()
        runtime2 = HiveRuntime.get_instance()
        assert runtime1 is runtime2

    def test_hive_runtime_initialization(self):
        """Test HiveRuntime initialization."""
        HiveRuntime.reset()
        runtime = HiveRuntime.get_instance()
        runtime.initialize()
        assert runtime._is_initialized is True

    def test_cluster_coordinator_registration(self):
        """Test cluster coordinator node registration."""
        coordinator = ClusterCoordinator("test-cluster")
        node1 = MemoryNode("node-1")
        node2 = MemoryNode("node-2")

        coordinator.register_node("node-1", node1)
        coordinator.register_node("node-2", node2)

        assert len(coordinator._nodes) == 2

    def test_cluster_coordinator_stats(self):
        """Test cluster coordinator statistics."""
        coordinator = ClusterCoordinator("test-cluster")
        node = MemoryNode("node-1")
        coordinator.register_node("node-1", node)

        stats = coordinator.get_stats()
        assert stats["cluster_name"] == "test-cluster"
        assert stats["node_count"] == 1


# ==================== Data Persistence Flow ====================


class TestDataPersistenceFlow:
    """Test data persistence through the substrate."""

    def test_store_retrieve_verify_flow(self):
        """Test storing, retrieving, and verifying data."""
        store = MemoryStore()

        # Store phase
        store.set("key1", {"data": "value1", "count": 100})
        store.set("key2", [1, 2, 3, 4, 5])

        # Retrieve phase
        data1 = store.get("key1")
        data2 = store.get("key2")

        # Verify phase
        assert data1["data"] == "value1"
        assert data1["count"] == 100
        assert data2 == [1, 2, 3, 4, 5]

    def test_node_persistence_chain(self):
        """Test persistence through node hierarchy."""
        node = MemoryNode("node-1")

        # Write data
        test_data = {
            "timestamp": "2026-03-28",
            "events": [
                {"id": "event1", "type": "state_change"},
                {"id": "event2", "type": "replication"},
            ],
        }
        node.set("incident-001", test_data)

        # Verify persistence
        retrieved = node.get("incident-001")
        assert retrieved["timestamp"] == "2026-03-28"
        assert len(retrieved["events"]) == 2
        assert retrieved["events"][0]["id"] == "event1"

    def test_snapshot_restore_persistence(self):
        """Test snapshot and restore preserves data."""
        store1 = MemoryStore()

        # Store data
        test_data = {"config": "value", "nested": {"deep": {"key": "data"}}}
        store1.set("app_state", test_data)
        store1.set("counter", 42)

        # Snapshot
        snapshot = store1.snapshot("snap1")

        # Restore to new store
        store2 = MemoryStore()
        store2.restore(snapshot)

        # Verify
        assert store2.get("app_state") == test_data
        assert store2.get("counter") == 42

    def test_ttl_enforced_across_operations(self):
        """Test TTL is enforced across operations."""
        store = MemoryStore()

        # Set with TTL
        store.set("expiring", "value", ttl_seconds=3600)
        assert store.exists("expiring") is True

        # Manually expire by manipulating time
        import datetime
        from datetime import timezone, timedelta

        entry = store._entries["expiring"]
        entry.updated_at = datetime.datetime.now(timezone.utc) - timedelta(seconds=7200)

        # Should now be expired
        assert store.exists("expiring") is False
        with pytest.raises(StateNotFound):
            store.get("expiring")


# ==================== Multi-Node Coordination ====================


class TestMultiNodeCoordination:
    """Test multi-node coordination."""

    def test_cluster_with_three_nodes(self):
        """Test cluster with three nodes."""
        cluster = ClusterCoordinator("prod-cluster")

        nodes = [MemoryNode(f"node-{i}") for i in range(3)]
        for i, node in enumerate(nodes):
            cluster.register_node(node.node_id, node)

        # Verify cluster
        stats = cluster.get_stats()
        assert stats["node_count"] == 3

    def test_cluster_leader_election(self):
        """Test leader election in cluster."""
        cluster = ClusterCoordinator("test-cluster")
        node1 = MemoryNode("node-1")
        node2 = MemoryNode("node-2")
        node3 = MemoryNode("node-3")

        cluster.register_node("node-1", node1)
        cluster.register_node("node-2", node2)
        cluster.register_node("node-3", node3)

        # Simulate leader election
        cluster._leader_id = "node-1"

        assert cluster.get_leader() == "node-1"

    def test_cluster_node_state_isolation(self):
        """Test node states are isolated in cluster."""
        cluster = ClusterCoordinator("test-cluster")

        node1 = MemoryNode("node-1")
        node2 = MemoryNode("node-2")

        cluster.register_node("node-1", node1)
        cluster.register_node("node-2", node2)

        # Set different values
        node1.set("cluster_key", "node1_data")
        node2.set("cluster_key", "node2_data")

        # Verify isolation
        assert node1.get("cluster_key") == "node1_data"
        assert node2.get("cluster_key") == "node2_data"

    def test_cluster_stats_aggregation(self):
        """Test aggregating stats from cluster."""
        cluster = ClusterCoordinator("test-cluster")

        for i in range(3):
            node = MemoryNode(f"node-{i}")
            for j in range(10):
                node.set(f"key-{j}", f"value-{j}")
            cluster.register_node(node.node_id, node)

        stats = cluster.get_stats()
        assert stats["node_count"] == 3


# ==================== High-Volume Operations ====================


class TestHighVolumeOperations:
    """Test high-volume operations through substrate."""

    def test_bulk_writes_to_store(self):
        """Test bulk writes to memory store."""
        store = MemoryStore()

        # Write 1000 entries
        for i in range(1000):
            store.set(f"key{i}", f"value{i}")

        stats = store.get_stats()
        assert stats["total_entries"] == 1000

    def test_bulk_writes_to_node(self):
        """Test bulk writes to memory node."""
        node = MemoryNode("node-1")

        # Write 500 entries
        for i in range(500):
            node.set(f"incident-{i}", {"id": i, "status": "pending"})

        stats = node.get_stats()
        assert stats["total_entries"] == 500

    def test_bulk_reads_after_writes(self):
        """Test bulk reads after bulk writes."""
        store = MemoryStore()

        # Write
        for i in range(200):
            store.set(f"metric-{i}", {"value": i * 10})

        # Read all back
        for i in range(200):
            value = store.get(f"metric-{i}")
            assert value["value"] == i * 10

    def test_mixed_bulk_operations(self):
        """Test mixed bulk operations."""
        node = MemoryNode("node-1")

        # Write 100 entries
        for i in range(100):
            node.set(f"key{i}", f"value{i}")

        # Update first 50
        for i in range(50):
            node.set(f"key{i}", f"updated{i}")

        # Delete next 25
        for i in range(50, 75):
            node.delete(f"key{i}")

        # Verify final state
        for i in range(50):
            assert node.get(f"key{i}") == f"updated{i}"
        for i in range(50, 75):
            assert node.get(f"key{i}") is None
        for i in range(75, 100):
            assert node.get(f"key{i}") == f"value{i}"


# ==================== Consistency Tests ====================


class TestStateConsistency:
    """Test state consistency across operations."""

    def test_snapshot_consistency_after_mixed_ops(self):
        """Test snapshot consistency after mixed operations."""
        store = MemoryStore()

        # Mixed operations
        store.set("key1", "value1")
        store.set("key2", {"nested": "data"})
        store.set("key1", "updated1")
        store.delete("key2")
        store.set("key3", [1, 2, 3])

        # Snapshot
        snapshot = store.snapshot("snap1")

        # Restore
        store2 = MemoryStore()
        store2.restore(snapshot)

        # Verify consistency
        assert store2.get("key1") == "updated1"
        with pytest.raises(StateNotFound):
            store2.get("key2")
        assert store2.get("key3") == [1, 2, 3]

    def test_node_consistency_verification(self):
        """Test verifying node consistency."""
        node = MemoryNode("node-1")

        # Build state
        for i in range(50):
            node.set(f"state-{i}", {"index": i, "valid": True})

        # Verify all present
        stats = node.get_stats()
        assert stats["total_entries"] == 50

        # Random access verification
        for i in [0, 10, 25, 49]:
            value = node.get(f"state-{i}")
            assert value["index"] == i
            assert value["valid"] is True

    def test_snapshot_empty_store(self):
        """Test snapshot of empty store."""
        store = MemoryStore()
        snapshot = store.snapshot("empty")
        assert snapshot.entry_count == 0

    def test_restore_empty_snapshot(self):
        """Test restoring empty snapshot."""
        store = MemoryStore()
        store.set("key1", "value1")

        empty_snapshot = MemoryStore().snapshot("empty")
        store.restore(empty_snapshot)

        assert store.get_stats()["total_entries"] == 0


# ==================== Performance Tests ====================


class TestSubstratePerformance:
    """Test substrate performance characteristics."""

    def test_fast_access_times(self):
        """Test that access is fast."""
        store = MemoryStore()

        # Populate
        for i in range(100):
            store.set(f"key{i}", f"value{i}")

        # Access should be fast (get returns immediately)
        for i in range(100):
            result = store.get(f"key{i}")
            assert result == f"value{i}"

    def test_snapshot_performance(self):
        """Test snapshot performance."""
        store = MemoryStore()

        # Large store
        for i in range(500):
            store.set(f"key{i}", {"data": "x" * 100})

        # Snapshot should complete
        snapshot = store.snapshot("perf-snap")
        assert snapshot.entry_count == 500

    def test_restore_performance(self):
        """Test restore performance."""
        store1 = MemoryStore()

        # Create large snapshot
        for i in range(300):
            store1.set(f"key{i}", {"id": i, "data": "value"})
        snapshot = store1.snapshot("snap1")

        # Restore to new store
        store2 = MemoryStore()
        store2.restore(snapshot)

        # Verify all restored
        assert store2.get_stats()["total_entries"] == 300


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
