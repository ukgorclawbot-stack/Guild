"""
Tests for Phase 5.4: Distributed Caching Support
"""

import pytest
from datetime import datetime, timedelta
from uaf.distributed_cache import (
    DistributedCacheConfig,
    DistributedCacheNode,
    DistributedCacheCluster,
    CacheEvent,
    CacheEventType,
    enable_distributed_caching
)


class TestDistributedCacheNode:
    """Test single cache node functionality"""
    
    def test_node_creation(self):
        """Test creating cache node"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        assert node.config.machine_id == "node1"
        assert len(node.local_cache) == 0
        assert len(node.cache_metadata) == 0
    
    def test_cache_set_and_get(self):
        """Test setting and getting values"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        # Set value
        assert node.set("key1", {"data": "value1"}) is True
        
        # Get value
        value = node.get("key1")
        assert value == {"data": "value1"}
    
    def test_cache_miss(self):
        """Test cache miss"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        value = node.get("nonexistent")
        assert value is None
    
    def test_cache_invalidate(self):
        """Test invalidating cache"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        # Set and verify
        node.set("key1", {"data": "value1"})
        assert node.get("key1") is not None
        
        # Invalidate and verify
        assert node.invalidate("key1") is True
        assert node.get("key1") is None
    
    def test_cache_invalidate_pattern(self):
        """Test invalidating by pattern"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        # Set multiple keys
        node.set("task_1", {"id": 1})
        node.set("task_2", {"id": 2})
        node.set("user_1", {"id": 1})
        
        # Invalidate all task_* keys
        count = node.invalidate_pattern("task_*")
        assert count == 2
        
        # Verify
        assert node.get("task_1") is None
        assert node.get("task_2") is None
        assert node.get("user_1") == {"id": 1}
    
    def test_cache_events(self):
        """Test cache event publishing"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        events = []
        node.subscribe(lambda e: events.append(e))
        
        # Trigger events
        node.set("key1", {"data": "value1"})
        node.invalidate("key1")
        
        # Verify events were published
        assert len(events) == 2
        assert events[0].event_type == CacheEventType.SET
        assert events[1].event_type == CacheEventType.INVALIDATE
    
    def test_cache_stats(self):
        """Test cache statistics"""
        config = DistributedCacheConfig(
            machine_id="node1",
            max_local_cache_size=100
        )
        node = DistributedCacheNode(config, mock_redis=True)
        
        # Set some values
        for i in range(10):
            node.set(f"key{i}", {"id": i})
        
        stats = node.get_stats()
        
        assert stats["machine_id"] == "node1"
        assert stats["local_cache_size"] == 10
        assert stats["max_local_cache_size"] == 100
        assert stats["cache_utilization_percent"] == 10.0
        assert "timestamp" in stats


class TestDistributedCacheCluster:
    """Test cache cluster functionality"""
    
    def test_cluster_creation(self):
        """Test creating cache cluster"""
        config = DistributedCacheConfig()
        cluster = DistributedCacheCluster(config, mock_redis=True)
        
        assert len(cluster.nodes) == 0
    
    def test_cluster_register_node(self):
        """Test registering nodes"""
        config = DistributedCacheConfig()
        cluster = DistributedCacheCluster(config, mock_redis=True)
        
        node = cluster.create_node("node1")
        
        assert "node1" in cluster.nodes
        assert cluster.nodes["node1"] == node
    
    def test_cluster_set_get(self):
        """Test set/get across cluster"""
        config = DistributedCacheConfig()
        cluster = DistributedCacheCluster(config, mock_redis=True)
        
        node = cluster.create_node("node1")
        
        # Set through cluster
        assert cluster.set("key1", {"data": "value1"}) is True
        
        # Get through cluster
        value = cluster.get("key1")
        assert value == {"data": "value1"}
    
    def test_cluster_multi_node(self):
        """Test multi-node cluster"""
        config = DistributedCacheConfig()
        cluster = DistributedCacheCluster(config, mock_redis=True)
        
        # Create multiple nodes
        node1 = cluster.create_node("node1")
        node2 = cluster.create_node("node2")
        
        # Set through cluster (uses primary)
        cluster.set("key1", {"data": "value1"})
        
        # Both nodes should be able to access (since they share Redis)
        assert node1.get("key1") == {"data": "value1"}
        assert node2.get("key1") == {"data": "value1"}
    
    def test_cluster_invalidate(self):
        """Test invalidating across cluster"""
        config = DistributedCacheConfig()
        cluster = DistributedCacheCluster(config, mock_redis=True)
        
        node = cluster.create_node("node1")
        
        # Set and verify
        cluster.set("key1", {"data": "value1"})
        assert cluster.get("key1") is not None
        
        # Invalidate through cluster
        assert cluster.invalidate("key1") is True
        assert cluster.get("key1") is None
    
    def test_cluster_stats(self):
        """Test cluster statistics"""
        config = DistributedCacheConfig()
        cluster = DistributedCacheCluster(config, mock_redis=True)
        
        node1 = cluster.create_node("node1")
        node2 = cluster.create_node("node2")
        
        # Set some values
        node1.set("key1", {"id": 1})
        node2.set("key2", {"id": 2})
        
        stats = cluster.get_cluster_stats()
        
        assert stats["cluster_size"] == 2
        assert "nodes" in stats
        assert "node1" in stats["nodes"]
        assert "node2" in stats["nodes"]


class TestCacheEventSerialization:
    """Test cache event serialization"""
    
    def test_cache_event_to_dict(self):
        """Test converting event to dict"""
        event = CacheEvent(
            event_type=CacheEventType.SET,
            timestamp=datetime(2025, 1, 22, 10, 0, 0),
            machine_id="node1",
            cache_key="key1",
            cache_value="value1",
            ttl_seconds=3600
        )
        
        data = event.to_dict()
        
        assert data["event_type"] == "cache_set"
        assert data["machine_id"] == "node1"
        assert data["cache_key"] == "key1"
        assert data["cache_value"] == "value1"
        assert data["ttl_seconds"] == 3600
    
    def test_cache_event_to_json(self):
        """Test converting event to JSON"""
        event = CacheEvent(
            event_type=CacheEventType.INVALIDATE,
            timestamp=datetime(2025, 1, 22, 10, 0, 0),
            machine_id="node1",
            cache_key="key1"
        )
        
        json_str = event.to_json()
        
        assert "cache_invalidate" in json_str
        assert "node1" in json_str
        assert "key1" in json_str
    
    def test_cache_event_from_dict(self):
        """Test creating event from dict"""
        data = {
            "event_type": "cache_set",
            "timestamp": "2025-01-22T10:00:00",
            "machine_id": "node1",
            "cache_key": "key1",
            "cache_value": "value1",
            "ttl_seconds": 3600
        }
        
        event = CacheEvent.from_dict(data)
        
        assert event.event_type == CacheEventType.SET
        assert event.machine_id == "node1"
        assert event.cache_key == "key1"


class TestDistributedCacheIntegration:
    """Integration tests"""
    
    def test_multi_node_cache_coherency(self):
        """Test cache coherency across nodes"""
        config = DistributedCacheConfig()
        cluster = DistributedCacheCluster(config, mock_redis=True)
        
        node1 = cluster.create_node("node1")
        node2 = cluster.create_node("node2")
        
        # Both nodes should share the same mock Redis store
        node1.config.enable_persistence = True
        node2.config.enable_persistence = True
        
        # Node1 sets value
        node1.set("key1", {"data": "value1"})
        
        # Node2 syncs and gets value
        node2.sync_from_redis()
        result = node2.get("key1")
        assert result == {"data": "value1"}, f"Expected {{'data': 'value1'}}, got {result}"
        
        # Node1 invalidates (this removes from Redis)
        node1.invalidate("key1")
        
        # Node2's local cache still has it (old copy)
        assert node2.get("key1") == {"data": "value1"}
        
        # But if we clear node2's local and sync again, it should be gone
        node2.local_cache.clear()
        node2.sync_from_redis()
        assert node2.get("key1") is None
    
    def test_cache_with_ttl(self):
        """Test cache with TTL"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        # Set with TTL
        node.set("key1", {"data": "value1"}, ttl_seconds=3600)
        
        # Should be retrievable
        assert node.get("key1") == {"data": "value1"}
        
        # Verify metadata
        assert node.cache_metadata["key1"]["ttl_seconds"] == 3600
    
    def test_orchestrator_integration(self):
        """Test integration with orchestrator"""
        class MockOrchestrator:
            def __init__(self):
                pass
        
        orchestrator = MockOrchestrator()
        cluster = enable_distributed_caching(orchestrator, mock_redis=True)
        
        # Verify cluster is attached
        assert hasattr(orchestrator, "distributed_cache")
        assert orchestrator.distributed_cache == cluster
        
        # Test usage
        cluster.set("key1", {"data": "value1"})
        assert cluster.get("key1") == {"data": "value1"}


class TestDistributedCachePerformance:
    """Performance tests"""
    
    def test_bulk_set_operations(self):
        """Test bulk cache operations"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        # Set 100 values
        for i in range(100):
            assert node.set(f"key{i}", {"id": i}) is True
        
        # Verify all retrievable
        for i in range(100):
            assert node.get(f"key{i}") == {"id": i}
    
    def test_cache_pattern_matching(self):
        """Test pattern matching performance"""
        config = DistributedCacheConfig(machine_id="node1")
        node = DistributedCacheNode(config, mock_redis=True)
        
        # Create cache entries with patterns
        for i in range(50):
            node.set(f"task_{i}", {"id": i})
            node.set(f"user_{i}", {"id": i})
        
        # Invalidate by pattern
        count = node.invalidate_pattern("task_*")
        assert count == 50
        
        # Verify users still exist
        assert node.get("user_0") is not None
