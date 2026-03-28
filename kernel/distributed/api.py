"""
REST API Endpoints for Distributed Autonomy Cluster Management

Provides FastAPI routes for:
- Cluster status and information
- Node health and metrics
- Leader election state
- Incident routing and history
- Metrics export
- Configuration management
"""

from typing import Optional, List
from datetime import datetime
import logging

try:
    from fastapi import APIRouter, HTTPException, Depends, Query
    from fastapi.responses import JSONResponse
except ImportError:
    APIRouter = None

from .api_models import (
    ClusterStatusResponse,
    ClusterListResponse,
    NodeStatusResponse,
    NodeListResponse,
    LeaderStatusResponse,
    IncidentRequest,
    IncidentResponse,
    IncidentHistoryResponse,
    MetricsSnapshot,
    DistributionPolicyRequest,
    DistributionPolicyResponse,
    ErrorResponse,
    NodeStateModel,
    HealthStatusModel,
)

logger = logging.getLogger(__name__)


class DistributedAutonomyAPI:
    """
    API endpoints for distributed autonomy cluster management.

    Provides REST endpoints for monitoring and managing distributed
    autonomy clusters, with focus on cluster health, leadership, and
    incident routing.
    """

    def __init__(self):
        """Initialize API endpoints."""
        if APIRouter is None:
            raise ImportError("FastAPI is required for API endpoints")

        self.router = APIRouter(
            prefix="/api/distributed-autonomy",
            tags=["distributed-autonomy"],
            responses={
                404: {"description": "Not found"},
                500: {"description": "Internal server error"},
            },
        )

        # Cluster endpoints
        self.router.get("/clusters")(self.list_clusters)
        self.router.get("/clusters/{cluster_id}/status")(self.get_cluster_status)
        self.router.get("/clusters/{cluster_id}/nodes")(self.get_cluster_nodes)
        self.router.get("/clusters/{cluster_id}/leader")(self.get_cluster_leader)

        # Incident endpoints
        self.router.get("/clusters/{cluster_id}/incidents")(self.get_incident_history)
        self.router.post("/clusters/{cluster_id}/incidents")(self.route_incident)

        # Metrics endpoint
        self.router.get("/clusters/{cluster_id}/metrics")(self.get_cluster_metrics)

        # Configuration endpoint
        self.router.put("/clusters/{cluster_id}/policy")(self.set_distribution_policy)

        # Store for demo/testing purposes
        self._cluster_data = {}

    # ========================================================================
    # Cluster Endpoints
    # ========================================================================

    async def list_clusters(self) -> ClusterListResponse:
        """
        List all distributed autonomy clusters.

        Returns:
            ClusterListResponse: List of clusters and summary
        """
        logger.info("Listing all clusters")

        # In real implementation, would query cluster registry
        clusters = []
        for cluster_id in self._cluster_data.keys():
            clusters.append(self._get_cluster_status_internal(cluster_id))

        return ClusterListResponse(clusters=clusters, total_clusters=len(clusters))

    async def get_cluster_status(self, cluster_id: str) -> ClusterStatusResponse:
        """
        Get full status of a cluster.

        Args:
            cluster_id: Cluster identifier

        Returns:
            ClusterStatusResponse: Complete cluster status

        Raises:
            HTTPException: If cluster not found
        """
        logger.info(f"Getting status for cluster {cluster_id}")

        if cluster_id not in self._cluster_data:
            raise HTTPException(
                status_code=404, detail=f"Cluster {cluster_id} not found"
            )

        return self._get_cluster_status_internal(cluster_id)

    async def get_cluster_nodes(self, cluster_id: str) -> NodeListResponse:
        """
        Get all nodes in a cluster.

        Args:
            cluster_id: Cluster identifier

        Returns:
            NodeListResponse: List of nodes in cluster

        Raises:
            HTTPException: If cluster not found
        """
        logger.info(f"Getting nodes for cluster {cluster_id}")

        if cluster_id not in self._cluster_data:
            raise HTTPException(
                status_code=404, detail=f"Cluster {cluster_id} not found"
            )

        # In real implementation, would query node registry
        nodes = self._cluster_data.get(cluster_id, {}).get("nodes", [])

        return NodeListResponse(
            cluster_id=cluster_id,
            total_nodes=len(nodes),
            active_nodes=len([n for n in nodes if n.get("state") == "ACTIVE"]),
            nodes=[self._node_to_response(node) for node in nodes],
        )

    async def get_cluster_leader(self, cluster_id: str) -> LeaderStatusResponse:
        """
        Get leader status for a cluster.

        Args:
            cluster_id: Cluster identifier

        Returns:
            LeaderStatusResponse: Leader information and status

        Raises:
            HTTPException: If cluster not found
        """
        logger.info(f"Getting leader for cluster {cluster_id}")

        if cluster_id not in self._cluster_data:
            raise HTTPException(
                status_code=404, detail=f"Cluster {cluster_id} not found"
            )

        cluster = self._cluster_data[cluster_id]
        leader_id = cluster.get("current_leader")

        return LeaderStatusResponse(
            cluster_id=cluster_id,
            current_leader_id=leader_id,
            leader_healthy=cluster.get("leader_healthy", False),
            lease_ttl_seconds=cluster.get("lease_ttl", 30),
            total_elections=cluster.get("elections", 0),
            election_failures=cluster.get("election_failures", 0),
            last_election_timestamp=cluster.get("last_election_time"),
        )

    # ========================================================================
    # Incident Endpoints
    # ========================================================================

    async def route_incident(
        self, cluster_id: str, request: IncidentRequest
    ) -> IncidentResponse:
        """
        Route an incident to a node in the cluster.

        Args:
            cluster_id: Target cluster
            request: IncidentRequest with incident details

        Returns:
            IncidentResponse: Routing result

        Raises:
            HTTPException: If routing fails
        """
        logger.info(f"Routing incident {request.incident_id} to cluster {cluster_id}")

        if cluster_id not in self._cluster_data:
            raise HTTPException(
                status_code=404, detail=f"Cluster {cluster_id} not found"
            )

        # In real implementation, would use incident distributor
        nodes = self._cluster_data[cluster_id].get("nodes", [])
        active_nodes = [n for n in nodes if n.get("state") == "ACTIVE"]

        if not active_nodes:
            raise HTTPException(
                status_code=503, detail="No active nodes available for incident routing"
            )

        # Round-robin selection for demo
        target_node = active_nodes[0]

        return IncidentResponse(
            incident_id=request.incident_id,
            routed_to_node=target_node.get("node_id", "unknown"),
            strategy_used=request.target_strategy or "ROUND_ROBIN",
            routing_latency_ms=5.0,
            success=True,
            message="Incident routed successfully",
        )

    async def get_incident_history(
        self, cluster_id: str, limit: int = Query(10, ge=1, le=100)
    ) -> IncidentHistoryResponse:
        """
        Get incident history for a cluster.

        Args:
            cluster_id: Cluster identifier
            limit: Maximum number of incidents to return (1-100)

        Returns:
            IncidentHistoryResponse: Recent incident samples

        Raises:
            HTTPException: If cluster not found
        """
        logger.info(f"Getting incident history for cluster {cluster_id}")

        if cluster_id not in self._cluster_data:
            raise HTTPException(
                status_code=404, detail=f"Cluster {cluster_id} not found"
            )

        cluster = self._cluster_data[cluster_id]
        limit = limit or 10

        return IncidentHistoryResponse(
            cluster_id=cluster_id,
            total_incidents=cluster.get("incidents_total", 0),
            recent_incidents=cluster.get("recent_incidents", [])[:limit],
        )

    # ========================================================================
    # Metrics Endpoints
    # ========================================================================

    async def get_cluster_metrics(self, cluster_id: str) -> MetricsSnapshot:
        """
        Get current metrics snapshot for a cluster.

        Args:
            cluster_id: Cluster identifier

        Returns:
            MetricsSnapshot: Current metrics

        Raises:
            HTTPException: If cluster not found
        """
        logger.info(f"Getting metrics for cluster {cluster_id}")

        if cluster_id not in self._cluster_data:
            raise HTTPException(
                status_code=404, detail=f"Cluster {cluster_id} not found"
            )

        cluster = self._cluster_data[cluster_id]

        return MetricsSnapshot(
            cluster_id=cluster_id,
            timestamp=datetime.utcnow(),
            active_nodes=cluster.get("active_nodes", 0),
            total_nodes=cluster.get("total_nodes", 0),
            incidents_routed=cluster.get("incidents_total", 0),
            dedup_hits=cluster.get("dedup_hits", 0),
            dedup_misses=cluster.get("dedup_misses", 0),
            dedup_cache_size=cluster.get("dedup_cache_size", 0),
            errors=cluster.get("errors", 0),
            current_leader=cluster.get("current_leader"),
        )

    # ========================================================================
    # Configuration Endpoints
    # ========================================================================

    async def set_distribution_policy(
        self, cluster_id: str, request: DistributionPolicyRequest
    ) -> DistributionPolicyResponse:
        """
        Set the distribution policy for a cluster.

        Args:
            cluster_id: Cluster identifier
            request: New policy request

        Returns:
            DistributionPolicyResponse: Policy change result

        Raises:
            HTTPException: If cluster not found
        """
        logger.info(f"Setting policy for cluster {cluster_id} to {request.new_policy}")

        if cluster_id not in self._cluster_data:
            raise HTTPException(
                status_code=404, detail=f"Cluster {cluster_id} not found"
            )

        cluster = self._cluster_data[cluster_id]
        old_policy = cluster.get("policy", "ROUND_ROBIN")

        # In real implementation, would update incident distributor
        cluster["policy"] = request.new_policy

        return DistributionPolicyResponse(
            cluster_id=cluster_id,
            old_policy=old_policy,
            new_policy=request.new_policy,
            message=f"Policy changed from {old_policy} to {request.new_policy}",
        )

    # ========================================================================
    # Internal Helper Methods
    # ========================================================================

    def _get_cluster_status_internal(self, cluster_id: str) -> ClusterStatusResponse:
        """Get internal cluster status."""
        cluster = self._cluster_data.get(cluster_id, {})
        nodes = cluster.get("nodes", [])
        active = len([n for n in nodes if n.get("state") == "ACTIVE"])
        healthy = len([n for n in nodes if n.get("health") == "HEALTHY"])

        return ClusterStatusResponse(
            cluster_id=cluster_id,
            state=cluster.get("state", "UNKNOWN"),
            total_nodes=len(nodes),
            active_nodes=active,
            healthy_nodes=healthy,
            current_leader=cluster.get("current_leader"),
            leader_healthy=cluster.get("leader_healthy", False),
            cluster_healthy=active > 0 and healthy > 0,
            uptime_seconds=cluster.get("uptime", 0),
            incidents_routed_total=cluster.get("incidents_total", 0),
            throughput_incidents_per_second=cluster.get("throughput", 0.0),
        )

    def _node_to_response(self, node: dict) -> NodeStatusResponse:
        """Convert internal node data to response model."""
        return NodeStatusResponse(
            node_id=node.get("node_id", "unknown"),
            cluster_id=node.get("cluster_id", "unknown"),
            state=NodeStateModel(node.get("state", "UNKNOWN")),
            health=HealthStatusModel(node.get("health", "UNHEALTHY")),
            latency_ms=node.get("latency_ms", 0.0),
            load=node.get("load", 0.0),
            incident_capacity=node.get("capacity", 0),
            memory_usage_percent=node.get("memory", 0.0),
            uptime_seconds=node.get("uptime", 0.0),
            last_heartbeat=node.get("last_heartbeat", datetime.utcnow()),
        )

    def register_router(self, app) -> None:
        """
        Register API router with FastAPI application.

        Args:
            app: FastAPI application instance
        """
        app.include_router(self.router)

    def set_cluster_data(self, cluster_id: str, data: dict) -> None:
        """
        Set cluster data for testing/demo.

        Args:
            cluster_id: Cluster identifier
            data: Cluster data dictionary
        """
        self._cluster_data[cluster_id] = data

    def get_cluster_data(self, cluster_id: str) -> dict:
        """
        Get cluster data.

        Args:
            cluster_id: Cluster identifier

        Returns:
            Cluster data dictionary
        """
        return self._cluster_data.get(cluster_id, {})
