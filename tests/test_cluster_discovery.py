"""
Track 1: Cluster Discovery and Node Health Tests

Tests for:
- ClusterMembership and node registration
- NodeRegistry operations
- Heartbeat monitoring
- Health checking
- Node state transitions
- Cluster topology
"""

import pytest
from datetime import datetime, timedelta
import time

from kernel.distributed.cluster import (
    ClusterMembership,
    NodeRegistry,
    NodeInfo,
    ClusterTopology,
    MembershipChangeListener,
)
from kernel.distributed.health import (
    HeartbeatMonitor,
    HealthChecker,
    HealthCheckResult,
    HealthMetrics,
)
from kernel.distributed.constants import (
    NodeState,
    ClusterState,
    HealthStatus,
    NodeConfig,
    ClusterConfig,
)
from kernel.distributed.exceptions import NodeNotFoundError


class TestNodeRegistry:
    """Test NodeRegistry operations"""

    def test_register_node(self):
        """Test registering a node"""
        registry = NodeRegistry()
        node = registry.register_node("node1", "localhost", 8000)

        assert node.node_id == "node1"
        assert node.host == "localhost"
        assert node.port == 8000
        assert node.state == NodeState.INITIALIZING

    def test_register_duplicate_node_fails(self):
        """Test registering duplicate node raises error"""
        registry = NodeRegistry()
        registry.register_node("node1", "localhost", 8000)

        with pytest.raises(ValueError):
            registry.register_node("node1", "localhost", 8001)

    def test_unregister_node(self):
        """Test unregistering a node"""
        registry = NodeRegistry()
        registry.register_node("node1", "localhost", 8000)
        registry.unregister_node("node1")

        with pytest.raises(NodeNotFoundError):
            registry.get_node("node1")

    def test_get_node(self):
        """Test getting node information"""
        registry = NodeRegistry()
        registered = registry.register_node("node1", "localhost", 8000)
        retrieved = registry.get_node("node1")

        assert retrieved.node_id == registered.node_id
        assert retrieved.host == registered.host
        assert retrieved.port == registered.port

    def test_get_nonexistent_node_fails(self):
        """Test getting nonexistent node raises error"""
        registry = NodeRegistry()

        with pytest.raises(NodeNotFoundError):
            registry.get_node("nonexistent")

    def test_update_node_state(self):
        """Test updating node state"""
        registry = NodeRegistry()
        registry.register_node("node1", "localhost", 8000)
        registry.update_node_state("node1", NodeState.HEALTHY)

        node = registry.get_node("node1")
        assert node.state == NodeState.HEALTHY

    def test_update_heartbeat(self):
        """Test updating heartbeat timestamp"""
        registry = NodeRegistry()
        node = registry.register_node("node1", "localhost", 8000)
        original_time = node.last_heartbeat

        time.sleep(0.01)  # Small delay
        registry.update_heartbeat("node1")

        updated_node = registry.get_node("node1")
        assert updated_node.last_heartbeat > original_time

    def test_get_healthy_nodes(self):
        """Test getting healthy nodes"""
        registry = NodeRegistry()
        registry.register_node("node1", "localhost", 8000)
        registry.register_node("node2", "localhost", 8001)

        registry.update_node_state("node1", NodeState.HEALTHY)
        registry.update_node_state("node2", NodeState.UNHEALTHY)

        healthy = registry.get_healthy_nodes(timeout_ms=5000)
        assert len(healthy) == 1
        assert healthy[0].node_id == "node1"


class TestClusterMembership:
    """Test ClusterMembership operations"""

    def test_add_node_to_cluster(self):
        """Test adding node to cluster"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        node = cluster.add_node("node1", "localhost", 8000)

        assert node.node_id == "node1"
        assert "node1" in cluster.topology.nodes

    def test_remove_node_from_cluster(self):
        """Test removing node from cluster"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.remove_node("node1")

        assert "node1" not in cluster.topology.nodes

    def test_cluster_state_transitions(self):
        """Test cluster state transitions"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        # Start in FORMING state
        assert cluster.topology.state == ClusterState.FORMING

        # Add first node - still degraded
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        assert cluster.topology.state == ClusterState.DEGRADED

        # Add second node - now stable
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node2", NodeState.HEALTHY)
        assert cluster.topology.state == ClusterState.STABLE

    def test_node_state_change_notification(self):
        """Test membership change listeners"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        changes = []

        class TestListener(MembershipChangeListener):
            def on_node_joined(self, node):
                changes.append(("joined", node.node_id))

            def on_node_left(self, node):
                changes.append(("left", node.node_id))

            def on_node_state_changed(self, node, old_state):
                changes.append(("state_changed", node.node_id, old_state, node.state))

        listener = TestListener()
        cluster.add_listener(listener)

        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.remove_node("node1")

        assert len(changes) == 3
        assert changes[0] == ("joined", "node1")
        assert changes[1][0] == "state_changed"
        assert changes[2] == ("left", "node1")

    def test_get_healthy_nodes(self):
        """Test getting healthy nodes"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)

        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.DEGRADED)

        healthy = cluster.get_healthy_nodes()
        assert len(healthy) == 1
        assert healthy[0].node_id == "node1"

    def test_cluster_is_healthy(self):
        """Test cluster health check"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        # Not enough healthy nodes
        assert not cluster.is_healthy()

        # Add second node
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        # Now healthy
        assert cluster.is_healthy()


class TestHeartbeatMonitor:
    """Test HeartbeatMonitor operations"""

    def test_record_heartbeat(self):
        """Test recording heartbeat"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)

        health_checker = HealthChecker(
            NodeConfig(node_id="test", host="localhost", port=8000)
        )
        monitor = HeartbeatMonitor(cluster, health_checker)

        monitor.record_heartbeat("node1")

        assert monitor.get_heartbeat_count("node1") == 1
        assert monitor.get_last_heartbeat_time("node1") is not None

    def test_multiple_heartbeats(self):
        """Test recording multiple heartbeats"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)

        health_checker = HealthChecker(
            NodeConfig(node_id="test", host="localhost", port=8000)
        )
        monitor = HeartbeatMonitor(cluster, health_checker)

        monitor.record_heartbeat("node1")
        monitor.record_heartbeat("node1")
        monitor.record_heartbeat("node1")

        assert monitor.get_heartbeat_count("node1") == 3

    def test_heartbeat_restores_healthy_state(self):
        """Test heartbeat restores healthy state from degraded"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.DEGRADED)

        health_checker = HealthChecker(
            NodeConfig(node_id="test", host="localhost", port=8000)
        )
        monitor = HeartbeatMonitor(cluster, health_checker)

        monitor.record_heartbeat("node1")

        node = cluster.registry.get_node("node1")
        assert node.state == NodeState.HEALTHY


class TestHealthChecker:
    """Test HealthChecker operations"""

    def test_health_check_result(self):
        """Test health check result"""
        config = NodeConfig(node_id="test", host="localhost", port=8000)
        checker = HealthChecker(config)

        node = NodeInfo(node_id="node1", host="localhost", port=8000)
        result = checker.check_health(node)

        assert result.node_id == "node1"
        assert result.status == HealthStatus.HEALTHY
        assert result.latency_ms >= 0

    def test_health_metrics_tracking(self):
        """Test health metrics are tracked"""
        config = NodeConfig(node_id="test", host="localhost", port=8000)
        checker = HealthChecker(config)

        node = NodeInfo(node_id="node1", host="localhost", port=8000)
        checker.check_health(node)
        checker.check_health(node)

        metrics = checker.get_health_metrics("node1")
        assert metrics is not None
        assert metrics.total_checks == 2
        assert metrics.successful_checks == 2

    def test_success_rate_calculation(self):
        """Test success rate calculation"""
        config = NodeConfig(node_id="test", host="localhost", port=8000)
        checker = HealthChecker(config)

        # Create a simple health metric
        metrics = HealthMetrics(node_id="node1", total_checks=10, successful_checks=8)
        assert metrics.success_rate == 0.8


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
