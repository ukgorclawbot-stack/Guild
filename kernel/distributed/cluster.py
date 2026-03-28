"""
Cluster Discovery and Membership Management

Handles:
- Dynamic node discovery
- Cluster membership tracking
- Node registry operations
- Membership change notifications
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set, Callable
import uuid

from .constants import NodeState, ClusterState, NodeConfig, ClusterConfig
from .exceptions import NodeNotFoundError, ClusterNotFormedException


@dataclass
class NodeInfo:
    """Information about a cluster node"""

    node_id: str
    host: str
    port: int
    state: NodeState = NodeState.INITIALIZING
    joined_at: datetime = field(default_factory=datetime.utcnow)
    last_heartbeat: datetime = field(default_factory=datetime.utcnow)
    version: str = "1.0.0"
    rack_id: Optional[str] = None
    datacenter_id: Optional[str] = None

    def is_healthy(self, timeout_ms: int) -> bool:
        """Check if node is healthy based on heartbeat"""
        elapsed_ms = (datetime.utcnow() - self.last_heartbeat).total_seconds() * 1000
        return self.state == NodeState.HEALTHY and elapsed_ms < timeout_ms

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "node_id": self.node_id,
            "host": self.host,
            "port": self.port,
            "state": self.state.value,
            "joined_at": self.joined_at.isoformat(),
            "last_heartbeat": self.last_heartbeat.isoformat(),
            "version": self.version,
            "rack_id": self.rack_id,
            "datacenter_id": self.datacenter_id,
        }


@dataclass
class ClusterTopology:
    """Information about cluster topology"""

    cluster_name: str
    state: ClusterState
    nodes: Dict[str, NodeInfo] = field(default_factory=dict)
    formed_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def healthy_node_count(self) -> int:
        """Count of healthy nodes"""
        return sum(1 for n in self.nodes.values() if n.state == NodeState.HEALTHY)

    @property
    def total_node_count(self) -> int:
        """Total node count"""
        return len(self.nodes)

    def get_healthy_nodes(self) -> List[NodeInfo]:
        """Get list of healthy nodes"""
        return [n for n in self.nodes.values() if n.state == NodeState.HEALTHY]

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "cluster_name": self.cluster_name,
            "state": self.state.value,
            "healthy_nodes": self.healthy_node_count,
            "total_nodes": self.total_node_count,
            "formed_at": self.formed_at.isoformat(),
            "nodes": {nid: n.to_dict() for nid, n in self.nodes.items()},
        }


class NodeRegistry:
    """Registry of nodes in the cluster"""

    def __init__(self):
        self._nodes: Dict[str, NodeInfo] = {}
        self._lock_counter = 0

    def register_node(
        self,
        node_id: str,
        host: str,
        port: int,
        rack_id: Optional[str] = None,
        datacenter_id: Optional[str] = None,
    ) -> NodeInfo:
        """Register a new node in the registry"""
        if node_id in self._nodes:
            raise ValueError(f"Node {node_id} already registered")

        node = NodeInfo(
            node_id=node_id,
            host=host,
            port=port,
            state=NodeState.INITIALIZING,
            rack_id=rack_id,
            datacenter_id=datacenter_id,
        )
        self._nodes[node_id] = node
        return node

    def unregister_node(self, node_id: str) -> None:
        """Unregister a node from the registry"""
        if node_id not in self._nodes:
            raise NodeNotFoundError(f"Node {node_id} not found")
        del self._nodes[node_id]

    def get_node(self, node_id: str) -> NodeInfo:
        """Get node information"""
        if node_id not in self._nodes:
            raise NodeNotFoundError(f"Node {node_id} not found")
        return self._nodes[node_id]

    def update_node_state(self, node_id: str, state: NodeState) -> None:
        """Update node state"""
        node = self.get_node(node_id)
        node.state = state

    def update_heartbeat(self, node_id: str) -> None:
        """Update node heartbeat timestamp"""
        node = self.get_node(node_id)
        node.last_heartbeat = datetime.utcnow()

    def get_all_nodes(self) -> List[NodeInfo]:
        """Get all registered nodes"""
        return list(self._nodes.values())

    def get_healthy_nodes(self, timeout_ms: int) -> List[NodeInfo]:
        """Get healthy nodes"""
        return [n for n in self._nodes.values() if n.is_healthy(timeout_ms)]

    def node_count(self) -> int:
        """Get total node count"""
        return len(self._nodes)

    def clear(self) -> None:
        """Clear all nodes (for testing)"""
        self._nodes.clear()


class MembershipChangeListener:
    """Listener for membership changes"""

    def on_node_joined(self, node: NodeInfo) -> None:
        """Called when node joins cluster"""
        pass

    def on_node_left(self, node: NodeInfo) -> None:
        """Called when node leaves cluster"""
        pass

    def on_node_state_changed(self, node: NodeInfo, old_state: NodeState) -> None:
        """Called when node state changes"""
        pass


class ClusterMembership:
    """Manages cluster membership and topology"""

    def __init__(
        self,
        cluster_config: ClusterConfig,
        node_registry: Optional[NodeRegistry] = None,
    ):
        self.config = cluster_config
        self.registry = node_registry or NodeRegistry()
        self.topology = ClusterTopology(
            cluster_name=cluster_config.name, state=ClusterState.FORMING
        )
        self._listeners: List[MembershipChangeListener] = []
        self._local_node_id: Optional[str] = None

    def set_local_node(self, node_id: str) -> None:
        """Set the local node ID"""
        self._local_node_id = node_id

    def get_local_node_id(self) -> Optional[str]:
        """Get the local node ID"""
        return self._local_node_id

    def add_node(
        self,
        node_id: str,
        host: str,
        port: int,
        rack_id: Optional[str] = None,
        datacenter_id: Optional[str] = None,
    ) -> NodeInfo:
        """Add a node to the cluster"""
        node = self.registry.register_node(node_id, host, port, rack_id, datacenter_id)
        self.topology.nodes[node_id] = node
        self._notify_node_joined(node)
        self._update_cluster_state()
        return node

    def remove_node(self, node_id: str) -> None:
        """Remove a node from the cluster"""
        node = self.registry.get_node(node_id)
        self.registry.unregister_node(node_id)
        del self.topology.nodes[node_id]
        self._notify_node_left(node)
        self._update_cluster_state()

    def update_node_state(self, node_id: str, state: NodeState) -> None:
        """Update node state"""
        node = self.registry.get_node(node_id)
        old_state = node.state
        node.state = state
        self.topology.nodes[node_id] = node
        self._notify_node_state_changed(node, old_state)
        self._update_cluster_state()

    def heartbeat(self, node_id: str) -> None:
        """Record heartbeat from node"""
        self.registry.update_heartbeat(node_id)
        node = self.registry.get_node(node_id)
        self.topology.nodes[node_id] = node

    def get_topology(self) -> ClusterTopology:
        """Get current cluster topology"""
        return self.topology

    def get_healthy_nodes(self) -> List[NodeInfo]:
        """Get list of healthy nodes"""
        return self.registry.get_healthy_nodes(self.config.heartbeat_timeout_ms)

    def is_healthy(self) -> bool:
        """Check if cluster is healthy"""
        healthy_count = len(self.get_healthy_nodes())
        return healthy_count >= self.config.min_nodes

    def add_listener(self, listener: MembershipChangeListener) -> None:
        """Add membership change listener"""
        self._listeners.append(listener)

    def remove_listener(self, listener: MembershipChangeListener) -> None:
        """Remove membership change listener"""
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _notify_node_joined(self, node: NodeInfo) -> None:
        """Notify listeners that node joined"""
        for listener in self._listeners:
            listener.on_node_joined(node)

    def _notify_node_left(self, node: NodeInfo) -> None:
        """Notify listeners that node left"""
        for listener in self._listeners:
            listener.on_node_left(node)

    def _notify_node_state_changed(self, node: NodeInfo, old_state: NodeState) -> None:
        """Notify listeners that node state changed"""
        for listener in self._listeners:
            listener.on_node_state_changed(node, old_state)

    def _update_cluster_state(self) -> None:
        """Update cluster state based on node health"""
        healthy_count = len(self.get_healthy_nodes())
        total_count = self.topology.total_node_count

        if healthy_count >= self.config.min_nodes:
            # All minimum nodes are healthy
            if self.topology.state in (ClusterState.FORMING, ClusterState.RECOVERING):
                self.topology.state = ClusterState.STABLE
            elif self.topology.state == ClusterState.DEGRADED:
                self.topology.state = ClusterState.STABLE
        else:
            # Not enough healthy nodes
            if self.topology.state == ClusterState.STABLE:
                self.topology.state = ClusterState.DEGRADED
            elif (
                self.topology.state == ClusterState.FORMING
                and healthy_count < self.config.min_nodes
            ):
                # Still forming, but mark as degraded if we have nodes but not enough healthy
                if total_count > 0:
                    self.topology.state = ClusterState.DEGRADED
