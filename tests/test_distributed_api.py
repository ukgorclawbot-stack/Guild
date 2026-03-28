"""
Tests for Distributed Autonomy REST API Endpoints

Tests cover:
- API model validation
- Endpoint functionality
- Request/response validation
- Error handling
- HTTP status codes
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from typing import Dict, Any

from kernel.distributed.api_models import (
    NodeStatusResponse,
    NodeListResponse,
    LeaderStatusResponse,
    IncidentRequest,
    IncidentResponse,
    ClusterStatusResponse,
    ClusterListResponse,
    MetricsSnapshot,
    DistributionPolicyRequest,
    DistributionPolicyResponse,
    NodeStateModel,
    HealthStatusModel,
    DistributionPolicyModel,
)
from kernel.distributed.api import DistributedAutonomyAPI


class TestAPIModels:
    """Test API Pydantic models."""

    def test_node_status_response_creation(self):
        """Test creating NodeStatusResponse."""
        node = NodeStatusResponse(
            node_id="node-1",
            cluster_id="cluster-1",
            state=NodeStateModel.ACTIVE,
            health=HealthStatusModel.HEALTHY,
            latency_ms=50.0,
            load=0.7,
            incident_capacity=100,
            memory_usage_percent=60.0,
            uptime_seconds=3600.0,
            last_heartbeat=datetime.utcnow(),
        )

        assert node.node_id == "node-1"
        assert node.state == NodeStateModel.ACTIVE
        assert node.load == 0.7

    def test_node_status_response_validation(self):
        """Test NodeStatusResponse validation."""
        # Invalid load (> 1.0)
        with pytest.raises(ValueError):
            NodeStatusResponse(
                node_id="node-1",
                cluster_id="cluster-1",
                state=NodeStateModel.ACTIVE,
                health=HealthStatusModel.HEALTHY,
                latency_ms=50.0,
                load=1.5,  # Invalid
                incident_capacity=100,
                memory_usage_percent=60.0,
                uptime_seconds=3600.0,
                last_heartbeat=datetime.utcnow(),
            )

    def test_node_list_response_creation(self):
        """Test creating NodeListResponse."""
        nodes = [
            NodeStatusResponse(
                node_id="node-1",
                cluster_id="cluster-1",
                state=NodeStateModel.ACTIVE,
                health=HealthStatusModel.HEALTHY,
                latency_ms=50.0,
                load=0.7,
                incident_capacity=100,
                memory_usage_percent=60.0,
                uptime_seconds=3600.0,
                last_heartbeat=datetime.utcnow(),
            )
        ]

        response = NodeListResponse(
            cluster_id="cluster-1", total_nodes=1, active_nodes=1, nodes=nodes
        )

        assert response.cluster_id == "cluster-1"
        assert response.total_nodes == 1
        assert len(response.nodes) == 1

    def test_leader_status_response_creation(self):
        """Test creating LeaderStatusResponse."""
        response = LeaderStatusResponse(
            cluster_id="cluster-1",
            current_leader_id="node-1",
            leader_healthy=True,
            lease_ttl_seconds=25.0,
            total_elections=1,
            election_failures=0,
            last_election_timestamp=datetime.utcnow(),
        )

        assert response.current_leader_id == "node-1"
        assert response.leader_healthy is True

    def test_incident_request_creation(self):
        """Test creating IncidentRequest."""
        request = IncidentRequest(
            incident_id="inc-1",
            incident_type="error",
            priority=50,
            data={"message": "test"},
        )

        assert request.incident_id == "inc-1"
        assert request.priority == 50

    def test_incident_response_creation(self):
        """Test creating IncidentResponse."""
        response = IncidentResponse(
            incident_id="inc-1",
            routed_to_node="node-1",
            strategy_used=DistributionPolicyModel.ROUND_ROBIN,
            routing_latency_ms=5.0,
            success=True,
            message="Success",
        )

        assert response.routed_to_node == "node-1"
        assert response.success is True

    def test_cluster_status_response_creation(self):
        """Test creating ClusterStatusResponse."""
        response = ClusterStatusResponse(
            cluster_id="cluster-1",
            state="ACTIVE",
            total_nodes=3,
            active_nodes=3,
            healthy_nodes=3,
            current_leader="node-1",
            leader_healthy=True,
            cluster_healthy=True,
            uptime_seconds=3600.0,
            incidents_routed_total=100,
            throughput_incidents_per_second=10.0,
        )

        assert response.cluster_id == "cluster-1"
        assert response.state == "ACTIVE"
        assert response.cluster_healthy is True

    def test_metrics_snapshot_creation(self):
        """Test creating MetricsSnapshot."""
        snapshot = MetricsSnapshot(
            cluster_id="cluster-1",
            timestamp=datetime.utcnow(),
            active_nodes=3,
            total_nodes=3,
            incidents_routed=100,
            dedup_hits=50,
            dedup_misses=10,
            dedup_cache_size=60,
            errors=0,
            current_leader="node-1",
        )

        assert snapshot.active_nodes == 3
        assert snapshot.dedup_hits == 50


class TestDistributedAutonomyAPI:
    """Test DistributedAutonomyAPI class."""

    def setup_method(self):
        """Setup test fixtures."""
        self.api = DistributedAutonomyAPI()
        self._setup_test_cluster()

    def _setup_test_cluster(self):
        """Setup test cluster data."""
        cluster_data = {
            "state": "ACTIVE",
            "current_leader": "node-1",
            "leader_healthy": True,
            "lease_ttl": 25.0,
            "elections": 1,
            "election_failures": 0,
            "last_election_time": datetime.utcnow(),
            "active_nodes": 3,
            "total_nodes": 3,
            "uptime": 3600,
            "incidents_total": 100,
            "throughput": 10.0,
            "policy": "ROUND_ROBIN",
            "dedup_hits": 50,
            "dedup_misses": 10,
            "dedup_cache_size": 60,
            "errors": 0,
            "recent_incidents": [],
            "nodes": [
                {
                    "node_id": "node-1",
                    "cluster_id": "cluster-1",
                    "state": "ACTIVE",
                    "health": "HEALTHY",
                    "latency_ms": 50.0,
                    "load": 0.5,
                    "capacity": 100,
                    "memory": 60.0,
                    "uptime": 3600.0,
                    "last_heartbeat": datetime.utcnow(),
                },
                {
                    "node_id": "node-2",
                    "cluster_id": "cluster-1",
                    "state": "ACTIVE",
                    "health": "HEALTHY",
                    "latency_ms": 60.0,
                    "load": 0.6,
                    "capacity": 100,
                    "memory": 70.0,
                    "uptime": 3600.0,
                    "last_heartbeat": datetime.utcnow(),
                },
                {
                    "node_id": "node-3",
                    "cluster_id": "cluster-1",
                    "state": "ACTIVE",
                    "health": "HEALTHY",
                    "latency_ms": 45.0,
                    "load": 0.4,
                    "capacity": 100,
                    "memory": 50.0,
                    "uptime": 3600.0,
                    "last_heartbeat": datetime.utcnow(),
                },
            ],
        }
        self.api.set_cluster_data("cluster-1", cluster_data)

    def test_api_initialization(self):
        """Test API initialization."""
        assert self.api is not None
        assert self.api.router is not None

    @pytest.mark.asyncio
    async def test_list_clusters_empty(self):
        """Test listing clusters when none exist."""
        api = DistributedAutonomyAPI()
        response = await api.list_clusters()

        assert response.total_clusters == 0
        assert len(response.clusters) == 0

    @pytest.mark.asyncio
    async def test_list_clusters_with_data(self):
        """Test listing clusters with data."""
        response = await self.api.list_clusters()

        assert response.total_clusters == 1
        assert len(response.clusters) == 1
        assert response.clusters[0].cluster_id == "cluster-1"

    @pytest.mark.asyncio
    async def test_get_cluster_status(self):
        """Test getting cluster status."""
        response = await self.api.get_cluster_status("cluster-1")

        assert response.cluster_id == "cluster-1"
        assert response.state == "ACTIVE"
        assert response.total_nodes == 3
        assert response.active_nodes == 3

    @pytest.mark.asyncio
    async def test_get_cluster_status_not_found(self):
        """Test getting status for non-existent cluster."""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await self.api.get_cluster_status("unknown-cluster")

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_cluster_nodes(self):
        """Test getting cluster nodes."""
        response = await self.api.get_cluster_nodes("cluster-1")

        assert response.cluster_id == "cluster-1"
        assert response.total_nodes == 3
        assert response.active_nodes == 3
        assert len(response.nodes) == 3
        assert response.nodes[0].node_id == "node-1"

    @pytest.mark.asyncio
    async def test_get_cluster_nodes_not_found(self):
        """Test getting nodes for non-existent cluster."""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await self.api.get_cluster_nodes("unknown-cluster")

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_cluster_leader(self):
        """Test getting cluster leader."""
        response = await self.api.get_cluster_leader("cluster-1")

        assert response.cluster_id == "cluster-1"
        assert response.current_leader_id == "node-1"
        assert response.leader_healthy is True
        assert response.total_elections == 1

    @pytest.mark.asyncio
    async def test_get_cluster_leader_not_found(self):
        """Test getting leader for non-existent cluster."""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await self.api.get_cluster_leader("unknown-cluster")

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_route_incident(self):
        """Test routing an incident."""
        request = IncidentRequest(
            incident_id="inc-1",
            incident_type="error",
            priority=50,
            data={"message": "test"},
        )

        response = await self.api.route_incident("cluster-1", request)

        assert response.incident_id == "inc-1"
        assert response.success is True
        assert response.routed_to_node is not None

    @pytest.mark.asyncio
    async def test_route_incident_no_active_nodes(self):
        """Test routing incident with no active nodes."""
        from fastapi import HTTPException

        # Create cluster with no active nodes
        self.api.set_cluster_data("cluster-2", {"nodes": []})

        request = IncidentRequest(
            incident_id="inc-1", incident_type="error", priority=50
        )

        with pytest.raises(HTTPException) as exc_info:
            await self.api.route_incident("cluster-2", request)

        assert exc_info.value.status_code == 503

    @pytest.mark.asyncio
    async def test_get_incident_history(self):
        """Test getting incident history."""
        response = await self.api.get_incident_history("cluster-1", limit=10)

        assert response.cluster_id == "cluster-1"
        assert response.total_incidents == 100

    @pytest.mark.asyncio
    async def test_get_incident_history_with_limit(self):
        """Test getting incident history with limit."""
        response = await self.api.get_incident_history("cluster-1", limit=5)

        assert response.cluster_id == "cluster-1"
        # Should respect limit
        assert len(response.recent_incidents) <= 5

    @pytest.mark.asyncio
    async def test_get_cluster_metrics(self):
        """Test getting cluster metrics."""
        response = await self.api.get_cluster_metrics("cluster-1")

        assert response.cluster_id == "cluster-1"
        assert response.active_nodes == 3
        assert response.incidents_routed == 100
        assert response.dedup_hits == 50

    @pytest.mark.asyncio
    async def test_set_distribution_policy(self):
        """Test setting distribution policy."""
        request = DistributionPolicyRequest(
            new_policy=DistributionPolicyModel.LEAST_LOADED
        )

        response = await self.api.set_distribution_policy("cluster-1", request)

        assert response.cluster_id == "cluster-1"
        assert response.new_policy == DistributionPolicyModel.LEAST_LOADED
        assert response.message is not None


class TestAPIEndpointCoverage:
    """Test coverage of all endpoints."""

    def test_all_endpoints_registered(self):
        """Test that all endpoints are registered."""
        api = DistributedAutonomyAPI()

        # Check that router is created
        assert api.router is not None

        # Router should have registered routes
        assert len(api.router.routes) > 0

    def test_cluster_endpoints_exist(self):
        """Test that cluster endpoints are registered."""
        api = DistributedAutonomyAPI()
        route_paths = [route.path for route in api.router.routes]

        # Should have cluster endpoints
        assert any("/clusters" in path for path in route_paths)

    def test_incident_endpoints_exist(self):
        """Test that incident endpoints are registered."""
        api = DistributedAutonomyAPI()
        route_paths = [route.path for route in api.router.routes]

        # Should have incident endpoints
        assert any("incidents" in path for path in route_paths)

    def test_metrics_endpoints_exist(self):
        """Test that metrics endpoints are registered."""
        api = DistributedAutonomyAPI()
        route_paths = [route.path for route in api.router.routes]

        # Should have metrics endpoints
        assert any("metrics" in path for path in route_paths)


class TestAPIErrorHandling:
    """Test API error handling."""

    def setup_method(self):
        """Setup test fixtures."""
        self.api = DistributedAutonomyAPI()

    @pytest.mark.asyncio
    async def test_cluster_not_found_error(self):
        """Test 404 error for missing cluster."""
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await self.api.get_cluster_status("nonexistent")

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_no_active_nodes_error(self):
        """Test 503 error when no active nodes."""
        from fastapi import HTTPException

        self.api.set_cluster_data("empty-cluster", {"nodes": []})

        request = IncidentRequest(
            incident_id="inc-1", incident_type="error", priority=50
        )

        with pytest.raises(HTTPException) as exc_info:
            await self.api.route_incident("empty-cluster", request)

        assert exc_info.value.status_code == 503


class TestAPIDataManagement:
    """Test API data management methods."""

    def test_set_and_get_cluster_data(self):
        """Test setting and getting cluster data."""
        api = DistributedAutonomyAPI()

        data = {"state": "ACTIVE", "nodes": []}
        api.set_cluster_data("cluster-1", data)

        retrieved = api.get_cluster_data("cluster-1")
        assert retrieved == data

    def test_get_nonexistent_cluster_data(self):
        """Test getting data for non-existent cluster."""
        api = DistributedAutonomyAPI()

        retrieved = api.get_cluster_data("nonexistent")
        assert retrieved == {}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
