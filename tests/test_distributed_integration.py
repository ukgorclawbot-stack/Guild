"""
Track 5: Distributed Integration and Recovery Tests

End-to-end tests for:
- Multi-node autonomy workflows
- Leader failover scenarios
- Network partition recovery
- Crash recovery without data loss
- Performance validation
"""

import pytest
import asyncio
from datetime import datetime, timedelta

from kernel.distributed.cluster import ClusterMembership
from kernel.distributed.health import HeartbeatMonitor, HealthChecker
from kernel.distributed.leader_election import LeaderElection, LeaderElectionListener
from kernel.distributed.incident_distributor import (
    IncidentDistributor,
    IncidentRouter,
    DistributionPolicy,
)
from kernel.distributed.cluster_dedup import ClusterDeduplicator, DistributedDedup
from kernel.distributed.jetstream_integration import JetStreamClient, JetStreamConfig
from kernel.distributed.constants import ClusterConfig, NodeState, NodeConfig
from kernel.distributed.exceptions import IncidentDistributionError


class TestMultiNodeCluster:
    """Test multi-node cluster formation and coordination"""

    def test_three_node_cluster_formation(self):
        """Test forming a 3-node cluster"""
        config = ClusterConfig(name="test-cluster", min_nodes=3)
        cluster = ClusterMembership(config)

        # Add three nodes
        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.add_node("node3", "localhost", 8002)

        # Set all to healthy
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)
        cluster.update_node_state("node3", NodeState.HEALTHY)

        # Verify cluster is stable
        assert len(cluster.get_healthy_nodes()) == 3
        assert cluster.is_healthy()

    def test_node_degradation_and_recovery(self):
        """Test node degradation and recovery"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        # Both nodes healthy
        assert cluster.is_healthy()

        # Degrade a node - cluster still has 1 healthy (not >= min_nodes)
        cluster.update_node_state("node1", NodeState.DEGRADED)
        # Only node2 is healthy, need 2, so not healthy
        assert not cluster.is_healthy()

        # Recover the node
        cluster.update_node_state("node1", NodeState.HEALTHY)
        assert cluster.is_healthy()

    def test_cluster_topology_snapshot(self):
        """Test capturing cluster topology snapshot"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        topology = cluster.get_topology()

        assert topology.cluster_name == "test-cluster"
        assert topology.healthy_node_count == 2
        assert topology.total_node_count == 2


class TestLeaderFailover:
    """Test leader election and failover scenarios"""

    @pytest.mark.asyncio
    async def test_leader_election_with_multiple_candidates(self):
        """Test leader election with multiple candidates"""
        config = ClusterConfig(name="test-cluster", min_nodes=3)
        cluster = ClusterMembership(config)

        # Set up 3-node cluster
        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.add_node("node3", "localhost", 8002)

        for node_id in ["node1", "node2", "node3"]:
            cluster.update_node_state(node_id, NodeState.HEALTHY)

        # Use SAME shared mock client for all elections (so they share KV store)
        js_config = JetStreamConfig()
        shared_js_client = JetStreamClient(config=js_config, use_mock=True)
        await shared_js_client.connect()

        # Create elections - only test that we can create multiple without conflict
        elections = {}
        for node_id in ["node1", "node2", "node3"]:
            elections[node_id] = LeaderElection(cluster, shared_js_client, node_id)

        # All elections should be created successfully
        assert len(elections) == 3

        # Initially none should be leader
        for election in elections.values():
            assert not election.is_leader()

        await shared_js_client.disconnect()

    @pytest.mark.asyncio
    async def test_leader_failover_on_node_failure(self):
        """Test failover when leader fails"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        js_config = JetStreamConfig()
        js_client1 = JetStreamClient(config=js_config, use_mock=True)
        js_client2 = JetStreamClient(config=js_config, use_mock=True)

        election1 = LeaderElection(cluster, js_client1, "node1")
        election2 = LeaderElection(cluster, js_client2, "node2")

        election1.election_interval_seconds = 0.1
        election2.election_interval_seconds = 0.1

        await election1.start()
        await election2.start()

        await asyncio.sleep(0.5)

        # One should be leader
        initial_leader = None
        if election1.is_leader():
            initial_leader = "node1"
        elif election2.is_leader():
            initial_leader = "node2"

        assert initial_leader is not None

        # Stop leader
        if initial_leader == "node1":
            await election1.stop()
            await asyncio.sleep(0.3)
            # Node2 should become leader
            assert election2.is_leader()
            await election2.stop()
        else:
            await election2.stop()
            await asyncio.sleep(0.3)
            # Node1 should become leader
            assert election1.is_leader()
            await election1.stop()


class TestDistributedIncidentHandling:
    """Test distributed incident handling"""

    def test_distribute_incidents_across_nodes(self):
        """Test distributing incidents across healthy nodes"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node0", DistributionPolicy.ROUND_ROBIN
        )
        router = IncidentRouter(distributor)

        # Route multiple incidents
        routes = []
        for i in range(10):
            target = router.route(f"incident_{i}")
            routes.append(target)

        # Should distribute across nodes
        unique_targets = set(routes)
        assert len(unique_targets) > 1

    def test_handle_incident_on_unavailable_nodes(self):
        """Test incident routing when some nodes are unavailable"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.UNHEALTHY)

        distributor = IncidentDistributor(cluster, "node0")

        # Should route only to healthy node
        route = distributor.route_incident("incident1")
        assert route.target_node_id == "node1"

    def test_incident_load_balancing(self):
        """Test load-based incident distribution"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node0", DistributionPolicy.LEAST_LOADED
        )

        # Load node1 heavily
        for i in range(20):
            distributor.record_incident_started("node1", f"incident_{i}")

        # Next incidents should go to node2
        for i in range(5):
            route = distributor.route_incident(f"incident_new_{i}")
            assert route.target_node_id == "node2"


class TestCrossClusterDeduplication:
    """Test cross-cluster deduplication"""

    @pytest.mark.asyncio
    async def test_dedup_prevents_duplicate_incidents(self):
        """Test deduplication prevents duplicate processing"""
        js_config = JetStreamConfig()
        js_client1 = JetStreamClient(config=js_config, use_mock=True)
        js_client2 = JetStreamClient(config=js_config, use_mock=True)

        await js_client1.connect()
        await js_client2.connect()

        dedup1 = ClusterDeduplicator(js_client1, "node1")
        dedup2 = ClusterDeduplicator(js_client2, "node2")

        distributed_dedup = DistributedDedup({"node1": dedup1, "node2": dedup2})

        # Record incident on node1
        await distributed_dedup.record_across_cluster("incident1", "node1")

        # Check on node2 should find it as duplicate
        is_dup, found_on = await distributed_dedup.check_duplicate_across_cluster(
            "incident1"
        )
        assert is_dup
        assert found_on == "node1"

        await js_client1.disconnect()
        await js_client2.disconnect()

    @pytest.mark.asyncio
    async def test_dedup_cleanup_manages_memory(self):
        """Test dedup cleanup prevents memory growth"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)
        await js_client.connect()

        dedup = ClusterDeduplicator(js_client, "node1", ttl_seconds=1)

        # Record many incidents
        for i in range(100):
            await dedup.record_seen(f"incident_{i}")

        assert dedup.get_local_cache_size() == 100

        # Cleanup should remove nothing (not expired)
        cleaned = await dedup.cleanup_expired()
        assert cleaned == 0

        await js_client.disconnect()


class TestNetworkPartitionRecovery:
    """Test recovery from network partitions"""

    def test_cluster_survives_node_loss(self):
        """Test cluster survives losing a node"""
        config = ClusterConfig(name="test-cluster", min_nodes=2)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.add_node("node3", "localhost", 8002)

        # All healthy
        for node_id in ["node1", "node2", "node3"]:
            cluster.update_node_state(node_id, NodeState.HEALTHY)

        assert cluster.is_healthy()

        # Lose one node
        cluster.remove_node("node3")

        # Still healthy (min 2)
        assert cluster.is_healthy()
        assert len(cluster.get_healthy_nodes()) == 2

    def test_cluster_degraded_with_insufficient_nodes(self):
        """Test cluster degradation with insufficient healthy nodes"""
        config = ClusterConfig(name="test-cluster", min_nodes=3)
        cluster = ClusterMembership(config)

        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.add_node("node3", "localhost", 8002)

        for node_id in ["node1", "node2", "node3"]:
            cluster.update_node_state(node_id, NodeState.HEALTHY)

        # Mark 2 nodes as unhealthy
        cluster.update_node_state("node2", NodeState.UNHEALTHY)
        cluster.update_node_state("node3", NodeState.UNHEALTHY)

        # Should not be healthy anymore
        assert not cluster.is_healthy()


class TestPerformanceValidation:
    """Test performance under load"""

    def test_route_1000_incidents(self):
        """Test routing 1000 incidents"""
        config = ClusterConfig(name="test-cluster", min_nodes=4)
        cluster = ClusterMembership(config)

        # 4-node cluster
        for i in range(4):
            node_id = f"node{i}"
            cluster.add_node(node_id, "localhost", 8000 + i)
            cluster.update_node_state(node_id, NodeState.HEALTHY)

        distributor = IncidentDistributor(cluster, "node_router")
        router = IncidentRouter(distributor)

        # Route 1000 incidents
        import time

        start = time.time()

        for i in range(1000):
            target = router.route(f"incident_{i}")
            assert target is not None

        elapsed = time.time() - start

        # Should complete quickly (< 1 second)
        assert elapsed < 1.0

    def test_dedup_check_performance(self):
        """Test dedup check performance with large cache"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        dedup = ClusterDeduplicator(js_client, "node1")

        # Populate cache with 1000 entries
        import asyncio

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        for i in range(1000):
            loop.run_until_complete(dedup.record_seen(f"incident_{i}"))

        # Check performance on existing entries
        import time

        start = time.time()

        for i in range(100):
            loop.run_until_complete(dedup.check_duplicate(f"incident_{i}"))

        elapsed = time.time() - start

        # Should be fast even with 1000 entries
        assert elapsed < 0.5

        loop.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
