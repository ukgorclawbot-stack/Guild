"""
Phase 5 Additional Edge Cases and Advanced Scenarios

Tests for:
- Complex failover scenarios
- Dedup edge cases
- Routing edge cases
- Performance under stress
"""

import pytest
import asyncio
from datetime import datetime, timedelta

from kernel.distributed.cluster import ClusterMembership
from kernel.distributed.leader_election import LeaderElection
from kernel.distributed.incident_distributor import (
    IncidentDistributor,
    DistributionPolicy,
)
from kernel.distributed.cluster_dedup import ClusterDeduplicator
from kernel.distributed.jetstream_integration import JetStreamClient, JetStreamConfig
from kernel.distributed.constants import ClusterConfig, NodeState
from kernel.distributed.exceptions import IncidentDistributionError


class TestEdgeCasesAndAdvancedScenarios:
    """Advanced test scenarios"""

    def test_cluster_with_single_node(self):
        """Test cluster with only one node"""
        config = ClusterConfig(name="single-node", min_nodes=1)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        assert cluster.is_healthy()
        assert len(cluster.get_healthy_nodes()) == 1

    def test_large_cluster_topology(self):
        """Test managing large cluster"""
        config = ClusterConfig(name="large-cluster", min_nodes=5)  # Lower min_nodes
        cluster = ClusterMembership(config)

        # Add 10 nodes
        for i in range(10):
            cluster.add_node(f"node{i}", "localhost", 8000 + i)
            cluster.update_node_state(f"node{i}", NodeState.HEALTHY)

        assert len(cluster.get_healthy_nodes()) == 10
        assert cluster.is_healthy()

        # Remove 5 nodes (still above min of 5)
        for i in range(5):
            cluster.remove_node(f"node{i}")

        assert len(cluster.get_healthy_nodes()) == 5
        assert cluster.is_healthy()

    def test_all_nodes_unhealthy(self):
        """Test cluster with all nodes unhealthy"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.UNHEALTHY)
        cluster.update_node_state("node2", NodeState.UNHEALTHY)

        assert not cluster.is_healthy()
        assert len(cluster.get_healthy_nodes()) == 0

    def test_rapid_node_state_changes(self):
        """Test rapid node state changes"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        # Rapid state changes
        states = [
            NodeState.HEALTHY,
            NodeState.DEGRADED,
            NodeState.UNHEALTHY,
            NodeState.HEALTHY,
        ]
        for state in states:
            cluster.update_node_state("node1", state)

        # Should handle state changes gracefully
        assert cluster.registry.get_node("node1").state == NodeState.HEALTHY

    def test_routing_with_all_nodes_degraded(self):
        """Test routing when all nodes are degraded"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.DEGRADED)
        cluster.update_node_state("node2", NodeState.DEGRADED)

        distributor = IncidentDistributor(cluster, "node0")

        # Should fail - no healthy nodes
        with pytest.raises(IncidentDistributionError):
            distributor.route_incident("incident1")

    @pytest.mark.asyncio
    async def test_concurrent_dedup_checks(self):
        """Test concurrent dedup checks"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)
        await js_client.connect()

        dedup = ClusterDeduplicator(js_client, "node1")

        # Record an incident
        await dedup.record_seen("concurrent_incident")

        # Check concurrently
        results = await asyncio.gather(
            *[dedup.check_duplicate("concurrent_incident") for _ in range(10)]
        )

        # All should report as duplicate
        assert all(results)

        await js_client.disconnect()

    def test_metrics_with_no_incidents(self):
        """Test metrics calculation with no incidents"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        distributor = IncidentDistributor(cluster, "node0")

        # Before any incidents, no metrics
        metrics = distributor.get_node_metrics("node1")
        assert metrics is None

        # Record an incident
        distributor.record_incident_started("node1", "incident1")

        # Now we should have metrics
        metrics = distributor.get_node_metrics("node1")
        assert metrics is not None
        assert metrics.active_incidents == 1
        assert metrics.load_factor > 0

    def test_routing_preserves_incident_id(self):
        """Test that routing preserves incident identity"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node0", DistributionPolicy.ROUND_ROBIN
        )

        incident_ids = [f"incident_{i}" for i in range(100)]
        routes = [distributor.route_incident(id) for id in incident_ids]

        # All incidents should be routed
        assert len(routes) == 100

        # Check that incident IDs are preserved in routes
        for i, route in enumerate(routes):
            assert route.incident_id == incident_ids[i]

    def test_dedup_with_duplicate_data(self):
        """Test dedup fingerprinting with identical data"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        dedup = ClusterDeduplicator(js_client, "node1")

        # Same data should produce same fingerprint
        data = {"error": "timeout", "service": "api"}
        fp1 = dedup._key_gen.generate_fingerprint(data)
        fp2 = dedup._key_gen.generate_fingerprint(data)

        assert fp1 == fp2

    def test_dedup_keys_uniqueness(self):
        """Test that dedup keys are unique per incident"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        dedup = ClusterDeduplicator(js_client, "node1")

        # Different incidents should have different keys
        key1 = dedup._key_gen.generate_key("incident1")
        key2 = dedup._key_gen.generate_key("incident2")

        assert key1 != key2
        assert "incident1" in key1
        assert "incident2" in key2


class TestStressAndPerformance:
    """Stress tests and performance validation"""

    def test_dedup_with_many_entries(self):
        """Test dedup with large number of entries"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        dedup = ClusterDeduplicator(js_client, "node1")

        # Add 500 entries
        import asyncio

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        for i in range(500):
            loop.run_until_complete(dedup.record_seen(f"incident_{i}"))

        assert dedup.get_local_cache_size() == 500

        # Check performance of lookups
        import time

        start = time.time()
        for i in range(500):
            loop.run_until_complete(dedup.check_duplicate(f"incident_{i}"))
        elapsed = time.time() - start

        # Should be fast even with 500 entries
        assert elapsed < 0.5

        loop.close()

    def test_routing_many_nodes(self):
        """Test routing with many nodes"""
        config = ClusterConfig(name="test-cluster", min_nodes=20)
        cluster = ClusterMembership(config)

        # Add 20 nodes
        for i in range(20):
            cluster.add_node(f"node{i}", "localhost", 8000 + i)
            cluster.update_node_state(f"node{i}", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node_router", DistributionPolicy.LEAST_LOADED
        )

        # Route 100 incidents
        import time

        start = time.time()
        for i in range(100):
            distributor.route_incident(f"incident_{i}")
        elapsed = time.time() - start

        # Should complete quickly
        assert elapsed < 0.5

    def test_cluster_state_consistency(self):
        """Test cluster state consistency under load"""
        config = ClusterConfig(name="test-cluster", min_nodes=5)
        cluster = ClusterMembership(config)

        # Add 5 nodes
        for i in range(5):
            cluster.add_node(f"node{i}", "localhost", 8000 + i)
            cluster.update_node_state(f"node{i}", NodeState.HEALTHY)

        initial_state = cluster.topology.state
        initial_count = cluster.topology.healthy_node_count

        # Perform many operations
        for i in range(100):
            cluster.heartbeat(f"node{i % 5}")

        # State should remain consistent
        assert cluster.topology.state == initial_state
        assert cluster.topology.healthy_node_count == initial_count


class TestNodeStateValidation:
    """Test node state validation and transitions"""

    def test_node_state_enum_values(self):
        """Test all node state values exist"""
        states = [
            NodeState.INITIALIZING,
            NodeState.HEALTHY,
            NodeState.DEGRADED,
            NodeState.UNHEALTHY,
            NodeState.LEAVING,
            NodeState.DEAD,
        ]

        assert len(states) == 6
        assert all(isinstance(s, NodeState) for s in states)

    def test_node_state_transitions(self):
        """Test valid node state transitions"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)

        # Should allow transitions
        transitions = [
            (NodeState.INITIALIZING, NodeState.HEALTHY),
            (NodeState.HEALTHY, NodeState.DEGRADED),
            (NodeState.DEGRADED, NodeState.UNHEALTHY),
            (NodeState.UNHEALTHY, NodeState.HEALTHY),  # Recovery
            (NodeState.HEALTHY, NodeState.LEAVING),
            (NodeState.LEAVING, NodeState.DEAD),
        ]

        for from_state, to_state in transitions:
            cluster.update_node_state("node1", from_state)
            cluster.update_node_state("node1", to_state)
            node = cluster.registry.get_node("node1")
            assert node.state == to_state


class TestDistributionPolicyValidation:
    """Test distribution policy validation"""

    def test_all_distribution_policies_supported(self):
        """Test all distribution policies are supported"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        policies = [
            DistributionPolicy.ROUND_ROBIN,
            DistributionPolicy.LEAST_LOADED,
            DistributionPolicy.RANDOM,
            DistributionPolicy.LOCAL_ONLY,
        ]

        for policy in policies:
            distributor = IncidentDistributor(cluster, "node0", policy)
            assert distributor.policy == policy

    def test_policy_switching(self):
        """Test switching distribution policies"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node0", DistributionPolicy.ROUND_ROBIN
        )

        # Switch policy
        distributor.set_policy(DistributionPolicy.LEAST_LOADED)
        assert distributor.policy == DistributionPolicy.LEAST_LOADED

        # Routes should still work
        route = distributor.route_incident("incident1")
        assert route.target_node_id == "node1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
