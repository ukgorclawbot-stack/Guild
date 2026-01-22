"""
Mesh Network - Self-Organizing Plugin Network with Peer-to-Peer Communication

This module creates a self-organizing mesh network where plugins can:
1. Communicate directly with each other via RPC
2. Discover peers and capabilities automatically
3. Route requests intelligently based on capability and load
4. Self-heal when nodes fail or become unavailable
5. Adapt topology for optimal performance

The mesh network extends the existing PluginIntelligenceMesh with
peer-to-peer capabilities while maintaining backward compatibility.
"""

import asyncio
import time
import uuid
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class NetworkTopologyType(Enum):
    """Types of network topologies for mesh organization."""

    FULL_MESH = "full_mesh"  # Every node connected to every other
    STAR = "star"  # Central hub with spokes
    RING = "ring"  # Circular connection pattern
    TREE = "tree"  # Hierarchical structure
    HYBRID = "hybrid"  # Combination of patterns
    ADAPTIVE = "adaptive"  # Dynamically changing based on load


class PeerConnectionType(Enum):
    """Types of peer connections in the mesh."""

    WEBSOCKET = "websocket"  # WebSocket for real-time communication
    HTTP = "http"  # HTTP/REST for request-response
    GRPC = "grpc"  # gRPC for high-performance RPC
    IPC = "ipc"  # Inter-process communication
    MEMORY = "memory"  # In-memory for same-process plugins


class MeshProtocolMessage(Enum):
    """Protocol messages for mesh communication."""

    PEER_DISCOVERY = "peer_discovery"
    CAPABILITY_ANNOUNCEMENT = "capability_announcement"
    CAPABILITY_REQUEST = "capability_request"
    CAPABILITY_RESPONSE = "capability_response"
    LOAD_REPORT = "load_report"
    HEALTH_CHECK = "health_check"
    TOPOLOGY_UPDATE = "topology_update"
    COLLABORATION_REQUEST = "collaboration_request"
    COLLABORATION_RESPONSE = "collaboration_response"


@dataclass
class PeerConnection:
    """Represents a connection to a peer in the mesh."""

    peer_id: str
    connection_type: PeerConnectionType
    endpoint: str
    established_at: datetime
    last_activity: datetime
    latency: float = 0.0  # milliseconds
    reliability: float = 1.0  # 0.0-1.0
    bandwidth: float = 0.0  # bytes/second
    active: bool = True


@dataclass
class MeshMessage:
    """Message format for mesh communication."""

    message_id: str
    message_type: MeshProtocolMessage
    sender_id: str
    recipient_id: Optional[str]  # None for broadcast
    payload: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: Optional[str] = None
    priority: int = 5  # 1-10, higher is more important


@dataclass
class NetworkTopology:
    """Represents the current network topology."""

    topology_type: NetworkTopologyType
    nodes: Dict[str, Dict[str, Any]]
    connections: Dict[str, List[str]]  # node_id -> list of connected node_ids
    metrics: Dict[str, float]
    last_updated: datetime = field(default_factory=datetime.now)


@dataclass
class CapabilityRoute:
    """Routing information for a capability."""

    capability: str
    providers: List[str]  # List of node IDs that provide this capability
    primary_provider: str
    backup_providers: List[str]
    load_distribution: Dict[str, float]  # node_id -> load percentage
    last_updated: datetime = field(default_factory=datetime.now)


class PeerDiscoveryService:
    """Service for discovering peers in the mesh network."""

    def __init__(self, mesh_network: "MeshNetwork"):
        """Initialize peer discovery service."""
        self.mesh_network = mesh_network
        self.discovery_interval = 30  # seconds
        self.discovery_methods = ["multicast", "broadcast", "registry"]
        self.known_peers: Dict[str, Dict[str, Any]] = {}

        logger.info("🔍 Peer Discovery Service initialized")

    async def start_discovery(self):
        """Start continuous peer discovery."""
        asyncio.create_task(self._periodic_discovery())
        logger.info("🔍 Peer discovery started")

    async def discover_peers(self) -> List[Dict[str, Any]]:
        """Discover available peers in the network."""
        discovered_peers = []

        # Method 1: Multicast discovery
        multicast_peers = await self._multicast_discovery()
        discovered_peers.extend(multicast_peers)

        # Method 2: Registry-based discovery
        registry_peers = await self._registry_discovery()
        discovered_peers.extend(registry_peers)

        # Method 3: Peer referral discovery
        referral_peers = await self._referral_discovery()
        discovered_peers.extend(referral_peers)

        # Remove duplicates and update known peers
        unique_peers = self._deduplicate_peers(discovered_peers)
        self._update_known_peers(unique_peers)

        logger.info(f"🔍 Discovered {len(unique_peers)} peers")
        return unique_peers

    async def announce_presence(self):
        """Announce this node's presence to the network."""
        announcement = {
            "node_id": self.mesh_network.node_id,
            "capabilities": list(self.mesh_network.local_capabilities.keys()),
            "endpoints": self.mesh_network.local_endpoints,
            "load": await self.mesh_network._get_current_load(),
            "timestamp": datetime.now().isoformat(),
        }

        # Broadcast announcement
        await self.mesh_network.broadcast_message(
            MeshMessage(
                message_id=f"announce-{uuid.uuid4().hex[:8]}",
                message_type=MeshProtocolMessage.CAPABILITY_ANNOUNCEMENT,
                sender_id=self.mesh_network.node_id,
                recipient_id=None,  # Broadcast
                payload=announcement,
            )
        )

        logger.debug(
            f"📢 Announced presence with {len(announcement['capabilities'])} capabilities"
        )

    async def _periodic_discovery(self):
        """Periodically discover new peers."""
        while True:
            try:
                await self.discover_peers()
                await self.announce_presence()
                await asyncio.sleep(self.discovery_interval)
            except Exception as e:
                logger.error(f"Error in peer discovery: {e}")
                await asyncio.sleep(self.discovery_interval * 2)

    async def _multicast_discovery(self) -> List[Dict[str, Any]]:
        """Discover peers using multicast."""
        # Placeholder for multicast discovery
        # In a real implementation, this would use UDP multicast
        return []

    async def _registry_discovery(self) -> List[Dict[str, Any]]:
        """Discover peers using a central registry."""
        # Check if there's a registry service available
        if hasattr(self.mesh_network.hive_core, "manager_hub"):
            hub = self.mesh_network.hive_core.manager_hub
            if hasattr(hub, "plugin_manager"):
                # Get registered plugins as potential peers
                plugins = hub.plugin_manager.list_plugins()
                peers = []

                for plugin in plugins:
                    if (
                        plugin["state"] == "running"
                        and plugin["name"] != self.mesh_network.node_id
                    ):
                        peers.append(
                            {
                                "node_id": plugin["name"],
                                "endpoint": f"plugin://{plugin['name']}",
                                "capabilities": [],  # Would be populated from plugin manifest
                                "discovery_method": "registry",
                            }
                        )

                return peers

        return []

    async def _referral_discovery(self) -> List[Dict[str, Any]]:
        """Discover peers through referrals from known peers."""
        referral_peers = []

        # Ask known peers for their peer lists
        for peer_id, _peer_info in self.known_peers.items():
            try:
                # Send peer list request
                response = await self.mesh_network.send_message_to_peer(
                    peer_id,
                    MeshMessage(
                        message_id=f"peer-list-{uuid.uuid4().hex[:8]}",
                        message_type=MeshProtocolMessage.PEER_DISCOVERY,
                        sender_id=self.mesh_network.node_id,
                        recipient_id=peer_id,
                        payload={"request": "peer_list"},
                    ),
                )

                if response and "peers" in response.payload:
                    for peer in response.payload["peers"]:
                        peer["discovery_method"] = "referral"
                        peer["referrer"] = peer_id
                        referral_peers.append(peer)

            except Exception as e:
                logger.debug(f"Failed to get referrals from {peer_id}: {e}")

        return referral_peers

    def _deduplicate_peers(self, peers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate peers from discovery results."""
        seen_peers = set()
        unique_peers = []

        for peer in peers:
            peer_key = peer.get("node_id", peer.get("endpoint", ""))
            if peer_key and peer_key not in seen_peers:
                seen_peers.add(peer_key)
                unique_peers.append(peer)

        return unique_peers

    def _update_known_peers(self, peers: List[Dict[str, Any]]):
        """Update the known peers registry."""
        for peer in peers:
            peer_id = peer.get("node_id")
            if peer_id:
                self.known_peers[peer_id] = {
                    **peer,
                    "last_seen": datetime.now(),
                    "discovery_count": self.known_peers.get(peer_id, {}).get(
                        "discovery_count", 0
                    )
                    + 1,
                }


class CapabilityRoutingTable:
    """Manages routing of capability requests to appropriate providers."""

    def __init__(self, mesh_network: "MeshNetwork"):
        """Initialize capability routing table."""
        self.mesh_network = mesh_network
        self.routes: Dict[str, CapabilityRoute] = {}
        self.load_metrics: Dict[str, float] = {}
        self.performance_history: Dict[str, List[float]] = {}

        logger.info("🗺️ Capability Routing Table initialized")

    async def update_capability_routes(self, node_id: str, capabilities: List[str]):
        """Update routing table with node capabilities."""
        for capability in capabilities:
            if capability not in self.routes:
                self.routes[capability] = CapabilityRoute(
                    capability=capability,
                    providers=[node_id],
                    primary_provider=node_id,
                    backup_providers=[],
                    load_distribution={node_id: 1.0},
                )
            else:
                route = self.routes[capability]
                if node_id not in route.providers:
                    route.providers.append(node_id)
                    # Redistribute load
                    self._redistribute_load(route)
                route.last_updated = datetime.now()

        logger.debug(
            f"🗺️ Updated routes for {node_id}: {len(capabilities)} capabilities"
        )

    async def find_best_provider(
        self, capability: str, context: Dict[str, Any] = None
    ) -> Optional[str]:
        """Find the best provider for a capability request."""
        if capability not in self.routes:
            return None

        route = self.routes[capability]
        context = context or {}

        # Score all providers
        provider_scores = []
        for provider in route.providers:
            score = await self._score_provider(provider, capability, context)
            provider_scores.append((provider, score))

        # Sort by score (highest first)
        provider_scores.sort(key=lambda x: x[1], reverse=True)

        if provider_scores:
            best_provider = provider_scores[0][0]
            logger.debug(
                f"🎯 Best provider for {capability}: {best_provider} (score: {provider_scores[0][1]:.2f})"
            )
            return best_provider

        return None

    async def remove_provider(self, node_id: str):
        """Remove a provider from all routes (e.g., when node goes offline)."""
        removed_count = 0

        for _capability, route in self.routes.items():
            if node_id in route.providers:
                route.providers.remove(node_id)
                removed_count += 1

                # Update primary provider if needed
                if route.primary_provider == node_id and route.providers:
                    route.primary_provider = route.providers[0]

                # Remove from backup providers
                if node_id in route.backup_providers:
                    route.backup_providers.remove(node_id)

                # Redistribute load
                if route.providers:
                    self._redistribute_load(route)

                route.last_updated = datetime.now()

        # Clean up load metrics
        if node_id in self.load_metrics:
            del self.load_metrics[node_id]

        logger.info(f"🗑️ Removed {node_id} from {removed_count} capability routes")

    async def get_routing_statistics(self) -> Dict[str, Any]:
        """Get routing table statistics."""
        total_capabilities = len(self.routes)
        total_providers = len(
            set(
                provider
                for route in self.routes.values()
                for provider in route.providers
            )
        )

        capability_distribution = {}
        for capability, route in self.routes.items():
            capability_distribution[capability] = len(route.providers)

        return {
            "total_capabilities": total_capabilities,
            "total_providers": total_providers,
            "capability_distribution": capability_distribution,
            "average_providers_per_capability": (
                sum(capability_distribution.values()) / total_capabilities
                if total_capabilities > 0
                else 0
            ),
            "load_metrics": dict(self.load_metrics),
        }

    async def _score_provider(
        self, provider: str, capability: str, context: Dict[str, Any]
    ) -> float:
        """Score a provider for a capability request."""
        base_score = 50.0

        # Factor 1: Current load (lower is better)
        load = self.load_metrics.get(provider, 0.5)
        load_score = (1.0 - load) * 30  # 0-30 points

        # Factor 2: Historical performance
        performance_score = (
            self._get_performance_score(provider, capability) * 20
        )  # 0-20 points

        # Factor 3: Connection quality
        connection_score = (
            await self._get_connection_score(provider) * 20
        )  # 0-20 points

        # Factor 4: Context-specific factors
        context_score = self._get_context_score(provider, context) * 10  # 0-10 points

        total_score = (
            base_score
            + load_score
            + performance_score
            + connection_score
            + context_score
        )
        return min(total_score, 100.0)

    def _get_performance_score(self, provider: str, capability: str) -> float:
        """Get historical performance score for a provider."""
        key = f"{provider}:{capability}"
        if key in self.performance_history:
            history = self.performance_history[key]
            if history:
                return sum(history) / len(history)
        return 0.5  # Default neutral score

    async def _get_connection_score(self, provider: str) -> float:
        """Get connection quality score for a provider."""
        connection = self.mesh_network.peer_connections.get(provider)
        if connection:
            # Score based on latency and reliability
            latency_score = max(
                0, 1.0 - (connection.latency / 1000)
            )  # Normalize latency
            reliability_score = connection.reliability
            return (latency_score + reliability_score) / 2
        return 0.5  # Default score for unknown connections

    def _get_context_score(self, provider: str, context: Dict[str, Any]) -> float:
        """Get context-specific score adjustments."""
        score = 0.5  # Base context score

        # Priority adjustments
        if context.get("priority") == "high":
            # Prefer providers with better performance for high priority
            score += 0.3
        elif context.get("priority") == "low":
            # Prefer less loaded providers for low priority
            load = self.load_metrics.get(provider, 0.5)
            score += (1.0 - load) * 0.2

        return min(score, 1.0)

    def _redistribute_load(self, route: CapabilityRoute):
        """Redistribute load among providers for a capability."""
        if not route.providers:
            return

        # Simple equal distribution for now
        # In a real implementation, this would consider provider capacity
        load_per_provider = 1.0 / len(route.providers)
        route.load_distribution = {
            provider: load_per_provider for provider in route.providers
        }


class MeshProtocol:
    """Protocol handler for mesh communication."""

    def __init__(self, mesh_network: "MeshNetwork"):
        """Initialize mesh protocol handler."""
        self.mesh_network = mesh_network
        self.message_handlers: Dict[MeshProtocolMessage, Callable] = {}
        self.pending_requests: Dict[str, asyncio.Future] = {}
        self.request_timeout = 30  # seconds

        self._register_default_handlers()
        logger.info("📡 Mesh Protocol initialized")

    def register_handler(self, message_type: MeshProtocolMessage, handler: Callable):
        """Register a message handler."""
        self.message_handlers[message_type] = handler
        logger.debug(f"📡 Registered handler for {message_type.value}")

    async def handle_message(self, message: MeshMessage) -> Optional[MeshMessage]:
        """Handle incoming mesh message."""
        logger.debug(
            f"📨 Handling message: {message.message_type.value} from {message.sender_id}"
        )

        handler = self.message_handlers.get(message.message_type)
        if handler:
            try:
                response = await handler(message)
                return response
            except Exception as e:
                logger.error(
                    f"Error handling message {message.message_type.value}: {e}"
                )
                return self._create_error_response(message, str(e))
        else:
            logger.warning(f"No handler for message type: {message.message_type.value}")
            return self._create_error_response(message, "Unknown message type")

    async def send_request(
        self, recipient: str, message: MeshMessage, timeout: float = None
    ) -> Optional[MeshMessage]:
        """Send a request message and wait for response."""
        timeout = timeout or self.request_timeout

        # Create future for response
        future = asyncio.Future()
        self.pending_requests[message.message_id] = future

        try:
            # Send message
            await self.mesh_network.send_message_to_peer(recipient, message)

            # Wait for response
            response = await asyncio.wait_for(future, timeout=timeout)
            return response

        except asyncio.TimeoutError:
            logger.warning(f"Request {message.message_id} to {recipient} timed out")
            return None
        except Exception as e:
            logger.error(f"Error sending request to {recipient}: {e}")
            return None
        finally:
            # Clean up pending request
            if message.message_id in self.pending_requests:
                del self.pending_requests[message.message_id]

    def handle_response(self, response: MeshMessage):
        """Handle response to a previous request."""
        correlation_id = response.correlation_id
        if correlation_id and correlation_id in self.pending_requests:
            future = self.pending_requests[correlation_id]
            if not future.done():
                future.set_result(response)

    def _register_default_handlers(self):
        """Register default protocol message handlers."""
        self.register_handler(
            MeshProtocolMessage.PEER_DISCOVERY, self._handle_peer_discovery
        )
        self.register_handler(
            MeshProtocolMessage.CAPABILITY_ANNOUNCEMENT,
            self._handle_capability_announcement,
        )
        self.register_handler(
            MeshProtocolMessage.CAPABILITY_REQUEST, self._handle_capability_request
        )
        self.register_handler(MeshProtocolMessage.LOAD_REPORT, self._handle_load_report)
        self.register_handler(
            MeshProtocolMessage.HEALTH_CHECK, self._handle_health_check
        )
        self.register_handler(
            MeshProtocolMessage.COLLABORATION_REQUEST,
            self._handle_collaboration_request,
        )

    async def _handle_peer_discovery(self, message: MeshMessage) -> MeshMessage:
        """Handle peer discovery request."""
        if message.payload.get("request") == "peer_list":
            # Return list of known peers
            peer_list = []
            for peer_id, connection in self.mesh_network.peer_connections.items():
                if connection.active:
                    peer_list.append(
                        {
                            "node_id": peer_id,
                            "endpoint": connection.endpoint,
                            "connection_type": connection.connection_type.value,
                        }
                    )

            return MeshMessage(
                message_id=f"peer-list-response-{uuid.uuid4().hex[:8]}",
                message_type=MeshProtocolMessage.PEER_DISCOVERY,
                sender_id=self.mesh_network.node_id,
                recipient_id=message.sender_id,
                payload={"peers": peer_list},
                correlation_id=message.message_id,
            )

        return self._create_error_response(message, "Unknown peer discovery request")

    async def _handle_capability_announcement(
        self, message: MeshMessage
    ) -> Optional[MeshMessage]:
        """Handle capability announcement from peer."""
        payload = message.payload
        node_id = payload.get("node_id", message.sender_id)
        capabilities = payload.get("capabilities", [])
        endpoints = payload.get("endpoints", {})

        # Update routing table
        await self.mesh_network.routing_table.update_capability_routes(
            node_id, capabilities
        )

        # Establish connection if not already connected
        if node_id not in self.mesh_network.peer_connections:
            await self.mesh_network._establish_peer_connection(node_id, endpoints)

        logger.info(
            f"📢 Processed capability announcement from {node_id}: {len(capabilities)} capabilities"
        )
        return None  # No response needed for announcements

    async def _handle_capability_request(self, message: MeshMessage) -> MeshMessage:
        """Handle capability request from peer."""
        capability = message.payload.get("capability")
        request_data = message.payload.get("data", {})
        context = message.payload.get("context", {})

        # Check if we can handle this capability
        if capability in self.mesh_network.local_capabilities:
            try:
                # Execute capability
                result = await self.mesh_network.local_capabilities[capability](
                    request_data, context
                )

                return MeshMessage(
                    message_id=f"capability-response-{uuid.uuid4().hex[:8]}",
                    message_type=MeshProtocolMessage.CAPABILITY_RESPONSE,
                    sender_id=self.mesh_network.node_id,
                    recipient_id=message.sender_id,
                    payload={"result": result, "success": True},
                    correlation_id=message.message_id,
                )
            except Exception as e:
                return MeshMessage(
                    message_id=f"capability-error-{uuid.uuid4().hex[:8]}",
                    message_type=MeshProtocolMessage.CAPABILITY_RESPONSE,
                    sender_id=self.mesh_network.node_id,
                    recipient_id=message.sender_id,
                    payload={"error": str(e), "success": False},
                    correlation_id=message.message_id,
                )
        else:
            return self._create_error_response(
                message, f"Capability '{capability}' not available"
            )

    async def _handle_load_report(self, message: MeshMessage) -> Optional[MeshMessage]:
        """Handle load report from peer."""
        node_id = message.sender_id
        load = message.payload.get("load", 0.5)

        # Update load metrics
        self.mesh_network.routing_table.load_metrics[node_id] = load

        logger.debug(f"📊 Updated load for {node_id}: {load:.2f}")
        return None  # No response needed

    async def _handle_health_check(self, message: MeshMessage) -> MeshMessage:
        """Handle health check request."""
        return MeshMessage(
            message_id=f"health-response-{uuid.uuid4().hex[:8]}",
            message_type=MeshProtocolMessage.HEALTH_CHECK,
            sender_id=self.mesh_network.node_id,
            recipient_id=message.sender_id,
            payload={
                "status": "healthy",
                "load": await self.mesh_network._get_current_load(),
                "capabilities": list(self.mesh_network.local_capabilities.keys()),
                "timestamp": datetime.now().isoformat(),
            },
            correlation_id=message.message_id,
        )

    async def _handle_collaboration_request(self, message: MeshMessage) -> MeshMessage:
        """Handle collaboration request from peer."""
        capability_needed = message.payload.get("capability_needed")

        # Check if we can collaborate
        if capability_needed in self.mesh_network.local_capabilities:
            # Accept collaboration
            return MeshMessage(
                message_id=f"collaboration-response-{uuid.uuid4().hex[:8]}",
                message_type=MeshProtocolMessage.COLLABORATION_RESPONSE,
                sender_id=self.mesh_network.node_id,
                recipient_id=message.sender_id,
                payload={
                    "accepted": True,
                    "capability": capability_needed,
                    "estimated_duration": "5-10 minutes",  # Placeholder
                },
                correlation_id=message.message_id,
            )
        else:
            # Decline collaboration
            return MeshMessage(
                message_id=f"collaboration-decline-{uuid.uuid4().hex[:8]}",
                message_type=MeshProtocolMessage.COLLABORATION_RESPONSE,
                sender_id=self.mesh_network.node_id,
                recipient_id=message.sender_id,
                payload={
                    "accepted": False,
                    "reason": f"Capability '{capability_needed}' not available",
                },
                correlation_id=message.message_id,
            )

    def _create_error_response(
        self, original_message: MeshMessage, error: str
    ) -> MeshMessage:
        """Create an error response message."""
        return MeshMessage(
            message_id=f"error-{uuid.uuid4().hex[:8]}",
            message_type=original_message.message_type,
            sender_id=self.mesh_network.node_id,
            recipient_id=original_message.sender_id,
            payload={"error": error, "success": False},
            correlation_id=original_message.message_id,
        )


class MeshNetwork:
    """
    Self-organizing plugin network with peer-to-peer communication.

    This network enables plugins to communicate directly with each other,
    discover capabilities automatically, route requests intelligently,
    and self-heal when nodes fail.
    """

    def __init__(self, node_id: str, hive_core=None):
        """Initialize mesh network for a node."""
        self.node_id = node_id
        self.hive_core = hive_core

        # Network components
        self.topology = NetworkTopology(
            topology_type=NetworkTopologyType.ADAPTIVE,
            nodes={},
            connections={},
            metrics={},
        )
        self.routing_table = CapabilityRoutingTable(self)
        self.peer_discovery = PeerDiscoveryService(self)
        self.mesh_protocol = MeshProtocol(self)

        # Connection management
        self.peer_connections: Dict[str, PeerConnection] = {}
        self.local_endpoints: Dict[str, str] = {}
        self.local_capabilities: Dict[str, Callable] = {}

        # Network state
        self.network_active = False
        self.auto_discovery = True
        self.self_healing = True

        logger.info(f"🕸️ Mesh Network initialized for node {node_id}")

    async def join_network(self, bootstrap_peers: List[str] = None) -> bool:
        """Join the mesh network."""
        logger.info(f"🔗 Node {self.node_id} joining mesh network...")

        try:
            # Start local services
            await self._start_local_services()

            # Discover and connect to peers
            if bootstrap_peers:
                await self._connect_to_bootstrap_peers(bootstrap_peers)

            # Start peer discovery
            if self.auto_discovery:
                await self.peer_discovery.start_discovery()

            # Start self-healing
            if self.self_healing:
                asyncio.create_task(self._self_healing_loop())

            self.network_active = True
            logger.success(f"✅ Node {self.node_id} joined mesh network")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to join mesh network: {e}")
            return False

    async def leave_network(self):
        """Leave the mesh network gracefully."""
        logger.info(f"👋 Node {self.node_id} leaving mesh network...")

        # Announce departure
        await self.broadcast_message(
            MeshMessage(
                message_id=f"departure-{uuid.uuid4().hex[:8]}",
                message_type=MeshProtocolMessage.TOPOLOGY_UPDATE,
                sender_id=self.node_id,
                recipient_id=None,
                payload={"action": "node_leaving", "node_id": self.node_id},
            )
        )

        # Close all connections
        for connection in self.peer_connections.values():
            await self._close_peer_connection(connection)

        self.network_active = False
        logger.info(f"👋 Node {self.node_id} left mesh network")

    async def register_capability(self, capability: str, handler: Callable):
        """Register a capability that this node can provide."""
        self.local_capabilities[capability] = handler

        # Update routing table
        await self.routing_table.update_capability_routes(self.node_id, [capability])

        # Announce capability to network
        await self.peer_discovery.announce_presence()

        logger.info(f"🎯 Registered capability: {capability}")

    async def request_capability(
        self, capability: str, data: Dict[str, Any], context: Dict[str, Any] = None
    ) -> Any:
        """Request a capability from the mesh network."""
        context = context or {}

        # Find best provider
        provider = await self.routing_table.find_best_provider(capability, context)
        if not provider:
            raise ValueError(f"No provider available for capability: {capability}")

        # Send capability request
        request = MeshMessage(
            message_id=f"capability-{uuid.uuid4().hex[:8]}",
            message_type=MeshProtocolMessage.CAPABILITY_REQUEST,
            sender_id=self.node_id,
            recipient_id=provider,
            payload={"capability": capability, "data": data, "context": context},
        )

        response = await self.mesh_protocol.send_request(provider, request)
        if response and response.payload.get("success"):
            return response.payload.get("result")
        else:
            error = (
                response.payload.get("error", "Unknown error")
                if response
                else "No response"
            )
            raise RuntimeError(f"Capability request failed: {error}")

    async def broadcast_message(self, message: MeshMessage):
        """Broadcast a message to all connected peers."""
        broadcast_tasks = []

        for peer_id in self.peer_connections:
            if self.peer_connections[peer_id].active:
                task = asyncio.create_task(self.send_message_to_peer(peer_id, message))
                broadcast_tasks.append(task)

        if broadcast_tasks:
            await asyncio.gather(*broadcast_tasks, return_exceptions=True)
            logger.debug(f"📡 Broadcasted message to {len(broadcast_tasks)} peers")

    async def send_message_to_peer(
        self, peer_id: str, message: MeshMessage
    ) -> Optional[MeshMessage]:
        """Send a message to a specific peer."""
        connection = self.peer_connections.get(peer_id)
        if not connection or not connection.active:
            logger.warning(f"No active connection to peer {peer_id}")
            return None

        try:
            # Send message based on connection type
            if connection.connection_type == PeerConnectionType.WEBSOCKET:
                return await self._send_websocket_message(connection, message)
            elif connection.connection_type == PeerConnectionType.HTTP:
                return await self._send_http_message(connection, message)
            elif connection.connection_type == PeerConnectionType.MEMORY:
                return await self._send_memory_message(connection, message)
            else:
                logger.warning(
                    f"Unsupported connection type: {connection.connection_type}"
                )
                return None

        except Exception as e:
            logger.error(f"Failed to send message to {peer_id}: {e}")
            # Mark connection as inactive
            connection.active = False
            return None

    async def get_network_status(self) -> Dict[str, Any]:
        """Get comprehensive network status."""
        routing_stats = await self.routing_table.get_routing_statistics()

        return {
            "node_id": self.node_id,
            "network_active": self.network_active,
            "topology_type": self.topology.topology_type.value,
            "connected_peers": len(
                [c for c in self.peer_connections.values() if c.active]
            ),
            "total_peers": len(self.peer_connections),
            "local_capabilities": len(self.local_capabilities),
            "routing_statistics": routing_stats,
            "network_health": await self._assess_network_health(),
        }

    async def _start_local_services(self):
        """Start local network services."""
        # Set up local endpoints
        self.local_endpoints = {
            "websocket": f"ws://localhost:8080/mesh/{self.node_id}",
            "http": f"http://localhost:8080/mesh/{self.node_id}",
            "memory": f"memory://{self.node_id}",
        }

        logger.debug(f"🚀 Local services started for {self.node_id}")

    async def _connect_to_bootstrap_peers(self, bootstrap_peers: List[str]):
        """Connect to bootstrap peers to join the network."""
        for peer_endpoint in bootstrap_peers:
            try:
                await self._establish_peer_connection_from_endpoint(peer_endpoint)
            except Exception as e:
                logger.warning(
                    f"Failed to connect to bootstrap peer {peer_endpoint}: {e}"
                )

    async def _establish_peer_connection(self, peer_id: str, endpoints: Dict[str, str]):
        """Establish connection to a peer."""
        # Choose best connection type based on available endpoints
        connection_type = self._choose_connection_type(endpoints)
        endpoint = endpoints.get(connection_type.value)

        if not endpoint:
            logger.warning(f"No suitable endpoint for peer {peer_id}")
            return

        connection = PeerConnection(
            peer_id=peer_id,
            connection_type=connection_type,
            endpoint=endpoint,
            established_at=datetime.now(),
            last_activity=datetime.now(),
        )

        # Test connection
        if await self._test_peer_connection(connection):
            self.peer_connections[peer_id] = connection
            logger.info(
                f"🔗 Established connection to {peer_id} via {connection_type.value}"
            )
        else:
            logger.warning(f"Failed to establish connection to {peer_id}")

    async def _establish_peer_connection_from_endpoint(self, endpoint: str):
        """Establish connection from endpoint string."""
        # Parse endpoint to determine connection type and peer ID
        # This is a simplified implementation
        if endpoint.startswith("ws://"):
            connection_type = PeerConnectionType.WEBSOCKET
        elif endpoint.startswith("http://"):
            connection_type = PeerConnectionType.HTTP
        elif endpoint.startswith("memory://"):
            connection_type = PeerConnectionType.MEMORY
        else:
            logger.warning(f"Unknown endpoint format: {endpoint}")
            return

        # Extract peer ID from endpoint (simplified)
        peer_id = endpoint.split("/")[-1]

        connection = PeerConnection(
            peer_id=peer_id,
            connection_type=connection_type,
            endpoint=endpoint,
            established_at=datetime.now(),
            last_activity=datetime.now(),
        )

        if await self._test_peer_connection(connection):
            self.peer_connections[peer_id] = connection
            logger.info(f"🔗 Connected to {peer_id} at {endpoint}")

    def _choose_connection_type(self, endpoints: Dict[str, str]) -> PeerConnectionType:
        """Choose the best connection type from available endpoints."""
        # Priority order: MEMORY > WEBSOCKET > HTTP > GRPC > IPC
        priority_order = [
            PeerConnectionType.MEMORY,
            PeerConnectionType.WEBSOCKET,
            PeerConnectionType.HTTP,
            PeerConnectionType.GRPC,
            PeerConnectionType.IPC,
        ]

        for conn_type in priority_order:
            if conn_type.value in endpoints:
                return conn_type

        # Default to HTTP if available
        if "http" in endpoints:
            return PeerConnectionType.HTTP

        # Return first available
        if endpoints:
            return PeerConnectionType(list(endpoints.keys())[0])

        return PeerConnectionType.HTTP  # Default fallback

    async def _test_peer_connection(self, connection: PeerConnection) -> bool:
        """Test if a peer connection is working."""
        try:
            # Send health check
            health_check = MeshMessage(
                message_id=f"health-{uuid.uuid4().hex[:8]}",
                message_type=MeshProtocolMessage.HEALTH_CHECK,
                sender_id=self.node_id,
                recipient_id=connection.peer_id,
                payload={"test": True},
            )

            response = await self._send_test_message(connection, health_check)
            return response is not None and response.payload.get("status") == "healthy"

        except Exception as e:
            logger.debug(f"Connection test failed for {connection.peer_id}: {e}")
            return False

    async def _send_test_message(
        self, connection: PeerConnection, message: MeshMessage
    ) -> Optional[MeshMessage]:
        """Send a test message to verify connection."""
        # Simplified test - in reality this would use the actual connection
        return MeshMessage(
            message_id=f"test-response-{uuid.uuid4().hex[:8]}",
            message_type=MeshProtocolMessage.HEALTH_CHECK,
            sender_id=connection.peer_id,
            recipient_id=self.node_id,
            payload={"status": "healthy"},
            correlation_id=message.message_id,
        )

    async def _send_websocket_message(
        self, connection: PeerConnection, message: MeshMessage
    ) -> Optional[MeshMessage]:
        """Send message via WebSocket."""
        # Placeholder for WebSocket implementation
        logger.debug(f"📡 Sending WebSocket message to {connection.peer_id}")
        return None

    async def _send_http_message(
        self, connection: PeerConnection, message: MeshMessage
    ) -> Optional[MeshMessage]:
        """Send message via HTTP."""
        # Placeholder for HTTP implementation
        logger.debug(f"📡 Sending HTTP message to {connection.peer_id}")
        return None

    async def _send_memory_message(
        self, connection: PeerConnection, message: MeshMessage
    ) -> Optional[MeshMessage]:
        """Send message via in-memory communication."""
        # For same-process plugins, we can use direct method calls
        logger.debug(f"📡 Sending memory message to {connection.peer_id}")

        # In a real implementation, this would route to the target plugin's message handler
        return await self.mesh_protocol.handle_message(message)

    async def _close_peer_connection(self, connection: PeerConnection):
        """Close a peer connection."""
        connection.active = False
        logger.debug(f"🔌 Closed connection to {connection.peer_id}")

    async def _self_healing_loop(self):
        """Self-healing loop to maintain network health."""
        while self.network_active:
            try:
                await self._perform_health_checks()
                await self._remove_failed_connections()
                await self._optimize_topology()
                await asyncio.sleep(60)  # Check every minute
            except Exception as e:
                logger.error(f"Error in self-healing loop: {e}")
                await asyncio.sleep(120)  # Wait longer on error

    async def _perform_health_checks(self):
        """Perform health checks on all peer connections."""
        health_check_tasks = []

        for peer_id, connection in self.peer_connections.items():
            if connection.active:
                task = asyncio.create_task(self._health_check_peer(peer_id, connection))
                health_check_tasks.append(task)

        if health_check_tasks:
            await asyncio.gather(*health_check_tasks, return_exceptions=True)
            logger.debug(
                f"🏥 Completed health checks for {len(health_check_tasks)} peers"
            )

    async def _health_check_peer(self, peer_id: str, connection: PeerConnection):
        """Perform health check on a specific peer."""
        try:
            health_check = MeshMessage(
                message_id=f"health-{uuid.uuid4().hex[:8]}",
                message_type=MeshProtocolMessage.HEALTH_CHECK,
                sender_id=self.node_id,
                recipient_id=peer_id,
                payload={"timestamp": datetime.now().isoformat()},
            )

            start_time = time.time()
            response = await self.mesh_protocol.send_request(
                peer_id, health_check, timeout=10
            )
            end_time = time.time()

            if response:
                # Update connection metrics
                connection.latency = (end_time - start_time) * 1000  # Convert to ms
                connection.last_activity = datetime.now()
                connection.reliability = min(
                    connection.reliability + 0.1, 1.0
                )  # Improve reliability
            else:
                # Health check failed
                connection.reliability = max(
                    connection.reliability - 0.2, 0.0
                )  # Decrease reliability
                if connection.reliability < 0.3:
                    connection.active = False
                    logger.warning(
                        f"🚨 Peer {peer_id} marked as inactive due to poor health"
                    )

        except Exception as e:
            logger.debug(f"Health check failed for {peer_id}: {e}")
            connection.reliability = max(connection.reliability - 0.3, 0.0)

    async def _remove_failed_connections(self):
        """Remove failed connections from the network."""
        failed_peers = []

        for peer_id, connection in self.peer_connections.items():
            if not connection.active or connection.reliability < 0.1:
                failed_peers.append(peer_id)

        for peer_id in failed_peers:
            del self.peer_connections[peer_id]
            await self.routing_table.remove_provider(peer_id)
            logger.info(f"🗑️ Removed failed peer: {peer_id}")

    async def _optimize_topology(self):
        """Optimize network topology for better performance."""
        # Simple optimization: ensure we have enough connections
        active_connections = len(
            [c for c in self.peer_connections.values() if c.active]
        )

        if active_connections < 3 and self.auto_discovery:
            # Try to discover more peers
            await self.peer_discovery.discover_peers()

    async def _get_current_load(self) -> float:
        """Get current load of this node."""
        # Simple load calculation based on active capabilities
        base_load = len(self.local_capabilities) * 0.1
        connection_load = len(self.peer_connections) * 0.05
        return min(base_load + connection_load, 1.0)

    async def _assess_network_health(self) -> str:
        """Assess overall network health."""
        active_connections = len(
            [c for c in self.peer_connections.values() if c.active]
        )
        avg_reliability = (
            sum(c.reliability for c in self.peer_connections.values())
            / len(self.peer_connections)
            if self.peer_connections
            else 1.0
        )

        if active_connections >= 3 and avg_reliability > 0.8:
            return "excellent"
        elif active_connections >= 2 and avg_reliability > 0.6:
            return "good"
        elif active_connections >= 1 and avg_reliability > 0.4:
            return "fair"
        else:
            return "poor"
