"""
API Models for Distributed Autonomy REST Endpoints

Pydantic models for request/response validation:
- Cluster status and configuration
- Node information and health
- Leader election state
- Incident routing requests/responses
- Metrics summaries
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from enum import Enum


class NodeStateModel(str, Enum):
    """Node state for API responses."""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    UNHEALTHY = "UNHEALTHY"
    LEAVING = "LEAVING"
    DEAD = "DEAD"
    UNKNOWN = "UNKNOWN"


class DistributionPolicyModel(str, Enum):
    """Distribution policy options."""

    ROUND_ROBIN = "ROUND_ROBIN"
    LEAST_LOADED = "LEAST_LOADED"
    RANDOM = "RANDOM"
    LOCAL_ONLY = "LOCAL_ONLY"


class HealthStatusModel(str, Enum):
    """Health status for nodes."""

    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"


# ============================================================================
# Node Models
# ============================================================================


class NodeStatusResponse(BaseModel):
    """Response model for individual node status."""

    node_id: str = Field(..., description="Unique node identifier")
    cluster_id: str = Field(..., description="Cluster this node belongs to")
    state: NodeStateModel = Field(..., description="Current node state")
    health: HealthStatusModel = Field(..., description="Node health status")
    latency_ms: float = Field(
        ..., description="Average latency to node in milliseconds"
    )
    load: float = Field(
        ..., ge=0.0, le=1.0, description="Current load factor (0.0-1.0)"
    )
    incident_capacity: int = Field(
        ..., description="Number of incidents node can process"
    )
    memory_usage_percent: float = Field(
        ..., ge=0.0, le=100.0, description="Memory usage percentage"
    )
    uptime_seconds: float = Field(..., description="Node uptime in seconds")
    last_heartbeat: datetime = Field(..., description="Timestamp of last heartbeat")

    model_config = ConfigDict(from_attributes=True)


class NodeListResponse(BaseModel):
    """Response model for node list."""

    cluster_id: str = Field(..., description="Cluster identifier")
    total_nodes: int = Field(..., description="Total number of nodes")
    active_nodes: int = Field(..., description="Number of active nodes")
    nodes: List[NodeStatusResponse] = Field(..., description="List of nodes")

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Leader Models
# ============================================================================


class LeaderStatusResponse(BaseModel):
    """Response model for leader status."""

    cluster_id: str = Field(..., description="Cluster identifier")
    current_leader_id: Optional[str] = Field(None, description="Current leader node ID")
    leader_healthy: bool = Field(..., description="Whether current leader is healthy")
    lease_ttl_seconds: float = Field(..., description="Time until leader lease expires")
    total_elections: int = Field(..., description="Total number of elections")
    election_failures: int = Field(..., description="Number of failed elections")
    last_election_timestamp: Optional[datetime] = Field(
        None, description="Last election timestamp"
    )

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Incident Models
# ============================================================================


class IncidentRequest(BaseModel):
    """Request model to route an incident."""

    incident_id: str = Field(..., description="Unique incident identifier")
    incident_type: str = Field(
        ..., description="Type of incident (e.g., 'error', 'alert')"
    )
    priority: int = Field(..., ge=1, le=100, description="Priority level (1-100)")
    data: Dict[str, Any] = Field(
        default_factory=dict, description="Incident data payload"
    )
    target_strategy: Optional[DistributionPolicyModel] = Field(
        None, description="Optional routing strategy override"
    )

    model_config = ConfigDict(from_attributes=True)


class IncidentResponse(BaseModel):
    """Response model after routing an incident."""

    incident_id: str = Field(..., description="Incident ID")
    routed_to_node: str = Field(..., description="Node the incident was routed to")
    strategy_used: DistributionPolicyModel = Field(
        ..., description="Strategy used for routing"
    )
    routing_latency_ms: float = Field(
        ..., description="Time taken to route in milliseconds"
    )
    success: bool = Field(..., description="Whether routing succeeded")
    message: str = Field(..., description="Status message")

    model_config = ConfigDict(from_attributes=True)


class IncidentHistoryResponse(BaseModel):
    """Response model for incident history."""

    cluster_id: str = Field(..., description="Cluster identifier")
    total_incidents: int = Field(..., description="Total incidents routed")
    recent_incidents: List[Dict[str, Any]] = Field(
        ..., description="Recent incident samples"
    )

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Cluster Models
# ============================================================================


class ClusterStatusResponse(BaseModel):
    """Response model for full cluster status."""

    cluster_id: str = Field(..., description="Cluster identifier")
    state: str = Field(
        ..., description="Cluster state (FORMING, ACTIVE, DEGRADED, FAILED)"
    )
    total_nodes: int = Field(..., description="Total number of nodes")
    active_nodes: int = Field(..., description="Number of active nodes")
    healthy_nodes: int = Field(..., description="Number of healthy nodes")
    current_leader: Optional[str] = Field(None, description="Current leader ID")
    leader_healthy: bool = Field(..., description="Whether leader is healthy")
    cluster_healthy: bool = Field(..., description="Whether cluster is overall healthy")
    uptime_seconds: float = Field(..., description="Cluster uptime")
    incidents_routed_total: int = Field(..., description="Total incidents routed")
    throughput_incidents_per_second: float = Field(
        ..., description="Current throughput"
    )

    model_config = ConfigDict(from_attributes=True)


class ClusterListResponse(BaseModel):
    """Response model for list of clusters."""

    clusters: List[ClusterStatusResponse] = Field(..., description="List of clusters")
    total_clusters: int = Field(..., description="Total number of clusters")

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Metrics Models
# ============================================================================


class MetricsSnapshot(BaseModel):
    """Response model for metrics snapshot."""

    cluster_id: str = Field(..., description="Cluster identifier")
    timestamp: datetime = Field(..., description="Snapshot timestamp")
    active_nodes: int = Field(..., description="Number of active nodes")
    total_nodes: int = Field(..., description="Total nodes")
    incidents_routed: int = Field(..., description="Total incidents routed")
    dedup_hits: int = Field(..., description="Dedup cache hits")
    dedup_misses: int = Field(..., description="Dedup cache misses")
    dedup_cache_size: int = Field(..., description="Dedup cache entries")
    errors: int = Field(..., description="Total errors")
    current_leader: Optional[str] = Field(None, description="Current leader")

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Configuration Models
# ============================================================================


class DistributionPolicyRequest(BaseModel):
    """Request model to change distribution policy."""

    new_policy: DistributionPolicyModel = Field(
        ..., description="New distribution policy"
    )

    model_config = ConfigDict(from_attributes=True)


class DistributionPolicyResponse(BaseModel):
    """Response model for policy change."""

    cluster_id: str = Field(..., description="Cluster ID")
    old_policy: DistributionPolicyModel = Field(..., description="Previous policy")
    new_policy: DistributionPolicyModel = Field(..., description="New policy")
    message: str = Field(..., description="Status message")

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Error Models
# ============================================================================


class ErrorResponse(BaseModel):
    """Standard error response model."""

    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional error details"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Error timestamp"
    )

    model_config = ConfigDict(from_attributes=True)


class ValidationErrorResponse(BaseModel):
    """Response model for validation errors."""

    error: str = Field(default="validation_error", description="Error type")
    message: str = Field(..., description="Validation error message")
    fields: Dict[str, str] = Field(..., description="Field-specific validation errors")

    model_config = ConfigDict(from_attributes=True)
