"""
Distributed Incident Routing and Distribution

Handles:
- Routing incidents to available nodes based on load/capability
- Distribution policies for incident assignment
- Incident router for multi-node delegation
- Load balancing across cluster
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Callable
from abc import ABC, abstractmethod

from .cluster import ClusterMembership, NodeInfo
from .constants import NodeState
from .exceptions import IncidentDistributionError


class DistributionPolicy(Enum):
    """Incident distribution policies"""

    ROUND_ROBIN = "round_robin"
    LEAST_LOADED = "least_loaded"
    RANDOM = "random"
    LOCAL_ONLY = "local_only"


@dataclass
class IncidentRoute:
    """Route for incident distribution"""

    incident_id: str
    source_node_id: str
    target_node_id: str
    policy: DistributionPolicy
    timestamp: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "incident_id": self.incident_id,
            "source_node_id": self.source_node_id,
            "target_node_id": self.target_node_id,
            "policy": self.policy.value,
            "timestamp": self.timestamp,
        }


@dataclass
class NodeLoadMetrics:
    """Load metrics for a node"""

    node_id: str
    active_incidents: int = 0
    completed_incidents: int = 0
    failed_incidents: int = 0
    avg_processing_time_ms: float = 0.0

    @property
    def load_factor(self) -> float:
        """Calculate relative load (0.0 to 1.0)"""
        # Active incidents contribute more to load
        return min(1.0, self.active_incidents / 100.0)

    @property
    def success_rate(self) -> float:
        """Calculate success rate"""
        total = self.completed_incidents + self.failed_incidents
        if total == 0:
            return 1.0
        return self.completed_incidents / total

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "node_id": self.node_id,
            "active_incidents": self.active_incidents,
            "completed_incidents": self.completed_incidents,
            "failed_incidents": self.failed_incidents,
            "avg_processing_time_ms": self.avg_processing_time_ms,
            "load_factor": self.load_factor,
            "success_rate": self.success_rate,
        }


class RoutingStrategy(ABC):
    """Base class for routing strategies"""

    @abstractmethod
    def select_node(
        self, candidates: List[NodeInfo], metrics: Dict[str, NodeLoadMetrics]
    ) -> Optional[NodeInfo]:
        """Select a node from candidates"""
        pass


class RoundRobinStrategy(RoutingStrategy):
    """Round-robin routing strategy"""

    def __init__(self):
        self._last_index = 0

    def select_node(
        self, candidates: List[NodeInfo], metrics: Dict[str, NodeLoadMetrics]
    ) -> Optional[NodeInfo]:
        """Select node using round-robin"""
        if not candidates:
            return None

        self._last_index = (self._last_index + 1) % len(candidates)
        return candidates[self._last_index]


class LeastLoadedStrategy(RoutingStrategy):
    """Least-loaded routing strategy"""

    def select_node(
        self, candidates: List[NodeInfo], metrics: Dict[str, NodeLoadMetrics]
    ) -> Optional[NodeInfo]:
        """Select least-loaded node"""
        if not candidates:
            return None

        # Sort by load factor and success rate
        sorted_nodes = sorted(
            candidates,
            key=lambda n: (
                metrics.get(n.node_id, NodeLoadMetrics(n.node_id)).load_factor,
                -metrics.get(n.node_id, NodeLoadMetrics(n.node_id)).success_rate,
            ),
        )

        return sorted_nodes[0]


class RandomStrategy(RoutingStrategy):
    """Random selection routing strategy"""

    def select_node(
        self, candidates: List[NodeInfo], metrics: Dict[str, NodeLoadMetrics]
    ) -> Optional[NodeInfo]:
        """Select random node"""
        if not candidates:
            return None

        import random

        return random.choice(candidates)


class LocalOnlyStrategy(RoutingStrategy):
    """Local-only routing strategy (no distribution)"""

    def __init__(self, local_node_id: str):
        self.local_node_id = local_node_id

    def select_node(
        self, candidates: List[NodeInfo], metrics: Dict[str, NodeLoadMetrics]
    ) -> Optional[NodeInfo]:
        """Select local node only"""
        for node in candidates:
            if node.node_id == self.local_node_id:
                return node
        return None


class IncidentDistributor:
    """Distributes incidents across cluster nodes"""

    def __init__(
        self,
        cluster: ClusterMembership,
        local_node_id: str,
        policy: DistributionPolicy = DistributionPolicy.LEAST_LOADED,
    ):
        self.cluster = cluster
        self.local_node_id = local_node_id
        self.policy = policy
        self._metrics: Dict[str, NodeLoadMetrics] = {}
        self._routes: Dict[str, IncidentRoute] = {}
        self._strategy = self._create_strategy(policy)

    def set_policy(self, policy: DistributionPolicy) -> None:
        """Set distribution policy"""
        self.policy = policy
        self._strategy = self._create_strategy(policy)

    def record_incident_started(self, node_id: str, incident_id: str) -> None:
        """Record incident started on node"""
        if node_id not in self._metrics:
            self._metrics[node_id] = NodeLoadMetrics(node_id=node_id)

        self._metrics[node_id].active_incidents += 1

    def record_incident_completed(
        self, node_id: str, incident_id: str, success: bool = True
    ) -> None:
        """Record incident completed on node"""
        if node_id not in self._metrics:
            self._metrics[node_id] = NodeLoadMetrics(node_id=node_id)

        metrics = self._metrics[node_id]
        if metrics.active_incidents > 0:
            metrics.active_incidents -= 1

        if success:
            metrics.completed_incidents += 1
        else:
            metrics.failed_incidents += 1

    def get_node_metrics(self, node_id: str) -> Optional[NodeLoadMetrics]:
        """Get metrics for a node"""
        return self._metrics.get(node_id)

    def get_all_metrics(self) -> Dict[str, NodeLoadMetrics]:
        """Get metrics for all nodes"""
        return dict(self._metrics)

    def route_incident(self, incident_id: str) -> Optional[IncidentRoute]:
        """Route incident to a node"""
        # Get healthy nodes
        healthy_nodes = self.cluster.get_healthy_nodes()
        if not healthy_nodes:
            raise IncidentDistributionError("No healthy nodes available")

        # Select target node
        target_node = self._strategy.select_node(healthy_nodes, self._metrics)
        if not target_node:
            raise IncidentDistributionError("Failed to select target node")

        # Create and record route
        route = IncidentRoute(
            incident_id=incident_id,
            source_node_id=self.local_node_id,
            target_node_id=target_node.node_id,
            policy=self.policy,
        )

        self._routes[incident_id] = route
        self.record_incident_started(target_node.node_id, incident_id)

        return route

    def get_route(self, incident_id: str) -> Optional[IncidentRoute]:
        """Get route for incident"""
        return self._routes.get(incident_id)

    def get_all_routes(self) -> Dict[str, IncidentRoute]:
        """Get all routes"""
        return dict(self._routes)

    def _create_strategy(self, policy: DistributionPolicy) -> RoutingStrategy:
        """Create routing strategy"""
        if policy == DistributionPolicy.ROUND_ROBIN:
            return RoundRobinStrategy()
        elif policy == DistributionPolicy.LEAST_LOADED:
            return LeastLoadedStrategy()
        elif policy == DistributionPolicy.RANDOM:
            return RandomStrategy()
        elif policy == DistributionPolicy.LOCAL_ONLY:
            return LocalOnlyStrategy(self.local_node_id)
        else:
            return LeastLoadedStrategy()


class IncidentRouter:
    """Routes incidents using configured strategy"""

    def __init__(self, distributor: IncidentDistributor):
        self.distributor = distributor
        self._listeners: List["RoutingListener"] = []

    def route(self, incident_id: str) -> str:
        """Route incident and return target node ID"""
        route = self.distributor.route_incident(incident_id)
        self._notify_routed(route)
        return route.target_node_id

    def add_listener(self, listener: "RoutingListener") -> None:
        """Add routing listener"""
        self._listeners.append(listener)

    def remove_listener(self, listener: "RoutingListener") -> None:
        """Remove routing listener"""
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _notify_routed(self, route: IncidentRoute) -> None:
        """Notify listeners of routing"""
        for listener in self._listeners:
            listener.on_incident_routed(route)


class RoutingListener:
    """Listener for routing events"""

    def on_incident_routed(self, route: IncidentRoute) -> None:
        """Called when incident is routed"""
        pass
