"""
Track 3: Distributed Incident Distribution Tests

Tests for:
- Incident routing to healthy nodes
- Distribution policies (round-robin, least-loaded, random)
- Load metrics tracking
- Routing strategies
- Route tracking and history
"""

import pytest
from kernel.distributed.incident_distributor import (
    IncidentDistributor,
    IncidentRouter,
    IncidentRoute,
    DistributionPolicy,
    NodeLoadMetrics,
    RoundRobinStrategy,
    LeastLoadedStrategy,
    RandomStrategy,
    LocalOnlyStrategy,
    RoutingListener,
)
from kernel.distributed.cluster import ClusterMembership, NodeInfo
from kernel.distributed.constants import ClusterConfig, NodeState
from kernel.distributed.exceptions import IncidentDistributionError


class TestNodeLoadMetrics:
    """Test NodeLoadMetrics operations"""

    def test_metrics_creation(self):
        """Test creating metrics"""
        metrics = NodeLoadMetrics(node_id="node1")

        assert metrics.node_id == "node1"
        assert metrics.load_factor == 0.0
        assert metrics.success_rate == 1.0

    def test_load_factor_calculation(self):
        """Test load factor calculation"""
        metrics = NodeLoadMetrics(node_id="node1", active_incidents=50)
        assert metrics.load_factor == 0.5

        metrics = NodeLoadMetrics(node_id="node1", active_incidents=100)
        assert metrics.load_factor == 1.0

        metrics = NodeLoadMetrics(node_id="node1", active_incidents=150)
        assert metrics.load_factor == 1.0  # Capped at 1.0

    def test_success_rate_calculation(self):
        """Test success rate calculation"""
        metrics = NodeLoadMetrics(
            node_id="node1", completed_incidents=80, failed_incidents=20
        )
        assert metrics.success_rate == 0.8

        metrics = NodeLoadMetrics(
            node_id="node1", completed_incidents=100, failed_incidents=0
        )
        assert metrics.success_rate == 1.0


class TestRoutingStrategies:
    """Test routing strategies"""

    def test_round_robin_strategy(self):
        """Test round-robin routing"""
        strategy = RoundRobinStrategy()
        nodes = [
            NodeInfo(node_id="node1", host="localhost", port=8000),
            NodeInfo(node_id="node2", host="localhost", port=8001),
            NodeInfo(node_id="node3", host="localhost", port=8002),
        ]
        metrics = {}

        # Should alternate between nodes
        selected1 = strategy.select_node(nodes, metrics)
        selected2 = strategy.select_node(nodes, metrics)
        selected3 = strategy.select_node(nodes, metrics)
        selected4 = strategy.select_node(nodes, metrics)

        assert selected1 != selected2
        assert selected2 != selected3
        assert selected3 != selected1
        assert selected4 == selected1  # Should cycle back

    def test_least_loaded_strategy(self):
        """Test least-loaded routing"""
        strategy = LeastLoadedStrategy()
        nodes = [
            NodeInfo(node_id="node1", host="localhost", port=8000),
            NodeInfo(node_id="node2", host="localhost", port=8001),
            NodeInfo(node_id="node3", host="localhost", port=8002),
        ]

        metrics = {
            "node1": NodeLoadMetrics(node_id="node1", active_incidents=50),
            "node2": NodeLoadMetrics(node_id="node2", active_incidents=10),
            "node3": NodeLoadMetrics(node_id="node3", active_incidents=30),
        }

        selected = strategy.select_node(nodes, metrics)
        assert selected.node_id == "node2"  # Least loaded

    def test_local_only_strategy(self):
        """Test local-only routing"""
        strategy = LocalOnlyStrategy("node2")
        nodes = [
            NodeInfo(node_id="node1", host="localhost", port=8000),
            NodeInfo(node_id="node2", host="localhost", port=8001),
            NodeInfo(node_id="node3", host="localhost", port=8002),
        ]
        metrics = {}

        selected = strategy.select_node(nodes, metrics)
        assert selected.node_id == "node2"

    def test_strategy_with_no_candidates(self):
        """Test strategy with no candidate nodes"""
        strategy = RoundRobinStrategy()
        selected = strategy.select_node([], {})
        assert selected is None


class TestIncidentDistributor:
    """Test IncidentDistributor operations"""

    def test_distributor_creation(self):
        """Test creating distributor"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        distributor = IncidentDistributor(
            cluster, "node1", DistributionPolicy.ROUND_ROBIN
        )

        assert distributor.local_node_id == "node1"
        assert distributor.policy == DistributionPolicy.ROUND_ROBIN

    def test_record_incident_started(self):
        """Test recording incident started"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        distributor = IncidentDistributor(cluster, "node1")
        distributor.record_incident_started("node1", "incident1")

        metrics = distributor.get_node_metrics("node1")
        assert metrics.active_incidents == 1

    def test_record_incident_completed(self):
        """Test recording incident completed"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        distributor = IncidentDistributor(cluster, "node1")
        distributor.record_incident_started("node1", "incident1")
        distributor.record_incident_completed("node1", "incident1", success=True)

        metrics = distributor.get_node_metrics("node1")
        assert metrics.active_incidents == 0
        assert metrics.completed_incidents == 1

    def test_route_incident(self):
        """Test routing incident to node"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        distributor = IncidentDistributor(cluster, "node2")
        route = distributor.route_incident("incident1")

        assert route.incident_id == "incident1"
        assert route.source_node_id == "node2"
        assert route.target_node_id == "node1"

    def test_route_incident_no_healthy_nodes_fails(self):
        """Test routing fails with no healthy nodes"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        distributor = IncidentDistributor(cluster, "node1")

        with pytest.raises(IncidentDistributionError):
            distributor.route_incident("incident1")

    def test_set_policy(self):
        """Test changing distribution policy"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)

        distributor = IncidentDistributor(
            cluster, "node1", DistributionPolicy.ROUND_ROBIN
        )
        assert distributor.policy == DistributionPolicy.ROUND_ROBIN

        distributor.set_policy(DistributionPolicy.LEAST_LOADED)
        assert distributor.policy == DistributionPolicy.LEAST_LOADED


class TestIncidentRouter:
    """Test IncidentRouter operations"""

    def test_router_creation(self):
        """Test creating router"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        distributor = IncidentDistributor(cluster, "node1")

        router = IncidentRouter(distributor)
        assert router.distributor == distributor

    def test_route_incident(self):
        """Test routing incident through router"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        distributor = IncidentDistributor(cluster, "node2")
        router = IncidentRouter(distributor)

        target_node = router.route("incident1")
        assert target_node == "node1"

    def test_routing_listener(self):
        """Test routing listener notifications"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        distributor = IncidentDistributor(cluster, "node2")
        router = IncidentRouter(distributor)

        events = []

        class TestListener(RoutingListener):
            def on_incident_routed(self, route):
                events.append(("routed", route.incident_id, route.target_node_id))

        listener = TestListener()
        router.add_listener(listener)

        router.route("incident1")

        assert len(events) == 1
        assert events[0] == ("routed", "incident1", "node1")


class TestDistributionPolicies:
    """Test different distribution policies"""

    def test_round_robin_policy(self):
        """Test round-robin distribution policy"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node0", DistributionPolicy.ROUND_ROBIN
        )

        # Route multiple incidents
        routes = []
        for i in range(4):
            route = distributor.route_incident(f"incident{i}")
            routes.append(route.target_node_id)

        # Should alternate between nodes
        assert routes[0] != routes[1]
        assert routes[1] != routes[2]
        assert routes[2] != routes[3]

    def test_least_loaded_policy(self):
        """Test least-loaded distribution policy"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node0", DistributionPolicy.LEAST_LOADED
        )

        # Load node1 heavily
        for i in range(10):
            distributor.record_incident_started("node1", f"incident{i}")

        # Next incident should go to node2
        route = distributor.route_incident("incident_new")
        assert route.target_node_id == "node2"

    def test_local_only_policy(self):
        """Test local-only distribution policy"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.add_node("node2", "localhost", 8001)
        cluster.update_node_state("node1", NodeState.HEALTHY)
        cluster.update_node_state("node2", NodeState.HEALTHY)

        distributor = IncidentDistributor(
            cluster, "node1", DistributionPolicy.LOCAL_ONLY
        )

        # Should always route to local node
        route = distributor.route_incident("incident1")
        assert route.target_node_id == "node1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
