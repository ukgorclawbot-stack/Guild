"""
Integration Scenarios for Distributed Autonomy (Track 5)

Complex multi-node test scenarios for integration testing of distributed
autonomy clusters under various conditions.

Scenarios:
- Multi-leader election under load
- Incident routing with node failures
- Leader failover during routing
- Network partition recovery
- Large cluster operations
"""

import asyncio
import time
import random
from dataclasses import dataclass, field
from datetime import datetime, UTC
from enum import Enum
from typing import Dict, List, Optional, Any, Callable


class ScenarioType(Enum):
    """Types of integration scenarios"""

    MULTI_LEADER_ELECTION = "multi_leader_election"
    INCIDENT_ROUTING_WITH_FAILURES = "incident_routing_with_failures"
    LEADER_FAILOVER_ROUTING = "leader_failover_routing"
    NETWORK_PARTITION_RECOVERY = "network_partition_recovery"
    LARGE_CLUSTER = "large_cluster"


@dataclass
class ScenarioNode:
    """Simulated cluster node for scenarios"""

    node_id: str
    state: str = "healthy"  # healthy, unhealthy, partitioned
    latency_ms: float = 10.0
    incident_count: int = 0
    is_leader: bool = False
    term: int = 0

    def is_available(self) -> bool:
        """Check if node is available for routing"""
        return self.state in ("healthy", "partitioned")


@dataclass
class SimulatedIncident:
    """Simulated incident for testing"""

    incident_id: str
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    routed_to: Optional[str] = None
    routing_latency_ms: float = 0.0
    failed: bool = False
    strategy: str = ""


@dataclass
class ScenarioMetrics:
    """Metrics collected during scenario"""

    total_incidents: int = 0
    successful_routes: int = 0
    failed_routes: int = 0
    avg_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    leader_elections: int = 0
    leader_changes: int = 0
    network_recoveries: int = 0
    total_time_ms: float = 0.0


class IntegrationScenario:
    """Base class for integration scenarios"""

    def __init__(self, cluster_size: int = 5):
        self.cluster_size = cluster_size
        self.nodes: Dict[str, ScenarioNode] = {}
        self.incidents: List[SimulatedIncident] = []
        self.metrics = ScenarioMetrics()
        self.start_time: Optional[float] = None
        self.event_log: List[Dict[str, Any]] = []

    def setup_cluster(self) -> None:
        """Initialize cluster nodes"""
        self.nodes = {
            f"node-{i}": ScenarioNode(
                node_id=f"node-{i}",
                state="healthy",
                latency_ms=random.uniform(5.0, 50.0),
            )
            for i in range(self.cluster_size)
        }
        # Elect initial leader
        self.nodes["node-0"].is_leader = True
        self.nodes["node-0"].term = 1
        self._log_event(
            "cluster_setup", f"Cluster initialized with {self.cluster_size} nodes"
        )

    def teardown_cluster(self) -> None:
        """Cleanup cluster"""
        self.nodes.clear()
        self._log_event("cluster_teardown", "Cluster destroyed")

    def _log_event(self, event_type: str, message: str, **kwargs: Any) -> None:
        """Log scenario event"""
        self.event_log.append(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "event_type": event_type,
                "message": message,
                **kwargs,
            }
        )

    def _simulate_latency(self, node_id: str) -> float:
        """Simulate network latency for a node"""
        node = self.nodes.get(node_id)
        if not node:
            return 100.0
        latency = node.latency_ms
        if node.state == "partitioned":
            latency *= 5  # Partitioned nodes have higher latency
        return max(latency, random.uniform(1.0, 200.0))

    async def run(self) -> None:
        """Run the scenario (to be overridden)"""
        raise NotImplementedError

    def get_metrics(self) -> ScenarioMetrics:
        """Get collected metrics"""
        if self.start_time:
            self.metrics.total_time_ms = (time.time() - self.start_time) * 1000
        return self.metrics


class MultiLeaderElectionScenario(IntegrationScenario):
    """Scenario: Multi-leader election under load

    Tests repeated leader elections while incidents are being routed.
    """

    async def run(self) -> None:
        """Run multi-leader election scenario"""
        self.setup_cluster()
        self.start_time = time.time()

        # Route incidents while triggering leader elections
        tasks = [
            self._route_incidents(duration_sec=2),
            self._trigger_elections(count=2),
        ]
        await asyncio.gather(*tasks)

        self.teardown_cluster()

    async def _route_incidents(self, duration_sec: float) -> None:
        """Route incidents continuously"""
        end_time = time.time() + duration_sec
        incident_num = 0
        while time.time() < end_time:
            incident_id = f"incident-{incident_num}"
            await self._route_incident(incident_id, "round_robin")
            incident_num += 1
            await asyncio.sleep(0.1)

    async def _route_incident(self, incident_id: str, strategy: str) -> None:
        """Route a single incident"""
        incident = SimulatedIncident(incident_id=incident_id, strategy=strategy)
        self.incidents.append(incident)
        self.metrics.total_incidents += 1

        # Select available node
        available = [
            n
            for n in self.nodes.values()
            if n.is_available() and not n.state == "unhealthy"
        ]
        if available:
            target = random.choice(available)
            latency = self._simulate_latency(target.node_id)
            incident.routed_to = target.node_id
            incident.routing_latency_ms = latency
            target.incident_count += 1
            self.metrics.successful_routes += 1
            self._log_event(
                "incident_routed",
                f"Routed {incident_id} to {target.node_id}",
                latency_ms=latency,
            )
        else:
            incident.failed = True
            self.metrics.failed_routes += 1
            self._log_event("incident_failed", f"Failed to route {incident_id}")

    async def _trigger_elections(self, count: int) -> None:
        """Trigger multiple leader elections"""
        for i in range(count):
            await asyncio.sleep(0.5)
            # Find current leader
            current_leader = None
            for node in self.nodes.values():
                if node.is_leader:
                    current_leader = node
                    break

            # Elect new leader
            if current_leader:
                current_leader.is_leader = False
                candidates = [
                    n
                    for n in self.nodes.values()
                    if n.node_id != current_leader.node_id
                ]
                if candidates:
                    new_leader = random.choice(candidates)
                    new_leader.is_leader = True
                    new_leader.term += 1
                    self.metrics.leader_elections += 1
                    self.metrics.leader_changes += 1
                    self._log_event(
                        "leader_elected",
                        f"Node {new_leader.node_id} elected as leader",
                        term=new_leader.term,
                    )


class IncidentRoutingWithFailuresScenario(IntegrationScenario):
    """Scenario: Incident routing with node failures

    Tests incident routing while nodes fail and recover.
    """

    async def run(self) -> None:
        """Run incident routing with failures scenario"""
        self.setup_cluster()
        self.start_time = time.time()

        tasks = [
            self._route_incidents_continuously(),
            self._simulate_node_failures(),
        ]
        await asyncio.gather(*tasks)

        self.teardown_cluster()

    async def _route_incidents_continuously(self) -> None:
        """Route incidents continuously for 4 seconds"""
        end_time = time.time() + 4
        incident_num = 0
        while time.time() < end_time:
            incident_id = f"incident-{incident_num}"
            await self._route_incident(incident_id)
            incident_num += 1
            await asyncio.sleep(0.05)

    async def _route_incident(self, incident_id: str) -> None:
        """Route incident with fallback on failure"""
        incident = SimulatedIncident(incident_id=incident_id, strategy="with_fallback")
        self.incidents.append(incident)
        self.metrics.total_incidents += 1

        # Try healthy nodes first, then unhealthy
        healthy = [n for n in self.nodes.values() if n.state == "healthy"]
        if healthy:
            target = random.choice(healthy)
            latency = self._simulate_latency(target.node_id)
            incident.routed_to = target.node_id
            incident.routing_latency_ms = latency
            target.incident_count += 1
            self.metrics.successful_routes += 1

    async def _simulate_node_failures(self) -> None:
        """Randomly fail and recover nodes"""
        for _ in range(2):
            await asyncio.sleep(1)
            # Fail a random node
            node = random.choice(list(self.nodes.values()))
            node.state = "unhealthy"
            self._log_event("node_failed", f"Node {node.node_id} failed")

            # Recovery after delay
            await asyncio.sleep(1)
            node.state = "healthy"
            self._log_event("node_recovered", f"Node {node.node_id} recovered")


class LeaderFailoverRoutingScenario(IntegrationScenario):
    """Scenario: Leader failover during incident routing

    Tests that incidents continue routing when leader fails.
    """

    async def run(self) -> None:
        """Run leader failover scenario"""
        self.setup_cluster()
        self.start_time = time.time()

        tasks = [
            self._route_incidents_for_duration(4),
            self._fail_and_elect_leaders(),
        ]
        await asyncio.gather(*tasks)

        self.teardown_cluster()

    async def _route_incidents_for_duration(self, duration_sec: float) -> None:
        """Route incidents for specified duration"""
        end_time = time.time() + duration_sec
        incident_num = 0
        while time.time() < end_time:
            incident_id = f"incident-{incident_num}"
            incident = SimulatedIncident(incident_id=incident_id)
            self.incidents.append(incident)
            self.metrics.total_incidents += 1

            available = [n for n in self.nodes.values() if n.state == "healthy"]
            if available:
                target = random.choice(available)
                latency = self._simulate_latency(target.node_id)
                incident.routed_to = target.node_id
                incident.routing_latency_ms = latency
                self.metrics.successful_routes += 1

            incident_num += 1
            await asyncio.sleep(0.1)

    async def _fail_and_elect_leaders(self) -> None:
        """Periodically fail leader and elect new one"""
        for _ in range(2):
            await asyncio.sleep(1)
            # Fail current leader
            leader = next((n for n in self.nodes.values() if n.is_leader), None)
            if leader:
                leader.is_leader = False
                leader.state = "unhealthy"
                self._log_event("leader_failed", f"Leader {leader.node_id} failed")

                # Elect new leader
                candidates = [
                    n
                    for n in self.nodes.values()
                    if n.state == "healthy" and not n.is_leader
                ]
                if candidates:
                    new_leader = random.choice(candidates)
                    new_leader.is_leader = True
                    new_leader.term += 1
                    self.metrics.leader_elections += 1
                    self._log_event(
                        "leader_elected",
                        f"New leader {new_leader.node_id} elected",
                    )

                # Recover old leader
                await asyncio.sleep(1)
                leader.state = "healthy"


class NetworkPartitionRecoveryScenario(IntegrationScenario):
    """Scenario: Network partition recovery

    Tests cluster recovery from network partitions.
    """

    async def run(self) -> None:
        """Run network partition scenario"""
        self.setup_cluster()
        self.start_time = time.time()

        tasks = [
            self._route_incidents_for_duration(4),
            self._create_and_recover_partitions(),
        ]
        await asyncio.gather(*tasks)

        self.teardown_cluster()

    async def _route_incidents_for_duration(self, duration_sec: float) -> None:
        """Route incidents for specified duration"""
        end_time = time.time() + duration_sec
        incident_num = 0
        while time.time() < end_time:
            incident_id = f"incident-{incident_num}"
            incident = SimulatedIncident(incident_id=incident_id)
            self.incidents.append(incident)
            self.metrics.total_incidents += 1

            available = [
                n for n in self.nodes.values() if n.state in ("healthy", "partitioned")
            ]
            if available:
                target = random.choice(available)
                latency = self._simulate_latency(target.node_id)
                incident.routed_to = target.node_id
                incident.routing_latency_ms = latency
                self.metrics.successful_routes += 1

            incident_num += 1
            await asyncio.sleep(0.1)

    async def _create_and_recover_partitions(self) -> None:
        """Create and recover from network partitions"""
        for _ in range(1):
            await asyncio.sleep(1)
            # Create partition
            nodes_list = list(self.nodes.values())
            partition_size = len(nodes_list) // 2
            for i in range(partition_size):
                nodes_list[i].state = "partitioned"
            self._log_event(
                "partition_created", f"Partition created with {partition_size} nodes"
            )

            await asyncio.sleep(1)
            # Recover partition
            for i in range(partition_size):
                nodes_list[i].state = "healthy"
            self.metrics.network_recoveries += 1
            self._log_event("partition_recovered", "Partition healed")


class LargeClusterScenario(IntegrationScenario):
    """Scenario: Large cluster operations

    Tests cluster with 20+ nodes.
    """

    def __init__(self):
        super().__init__(cluster_size=25)

    async def run(self) -> None:
        """Run large cluster scenario"""
        self.setup_cluster()
        self.start_time = time.time()

        tasks = [
            self._route_incidents_for_duration(3),
        ]
        await asyncio.gather(*tasks)

        self.teardown_cluster()

    async def _route_incidents_for_duration(self, duration_sec: float) -> None:
        """Route incidents continuously"""
        end_time = time.time() + duration_sec
        incident_num = 0
        while time.time() < end_time:
            incident_id = f"incident-{incident_num}"
            incident = SimulatedIncident(incident_id=incident_id)
            self.incidents.append(incident)
            self.metrics.total_incidents += 1

            available = [n for n in self.nodes.values() if n.state == "healthy"]
            if available:
                target = random.choice(available)
                latency = self._simulate_latency(target.node_id)
                incident.routed_to = target.node_id
                incident.routing_latency_ms = latency
                target.incident_count += 1
                self.metrics.successful_routes += 1

            incident_num += 1
            await asyncio.sleep(0.02)
