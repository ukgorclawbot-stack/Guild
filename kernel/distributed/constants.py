"""
Distributed Autonomy Constants and Configurations
"""

from enum import Enum
from dataclasses import dataclass
from typing import Optional


class NodeState(Enum):
    """Node lifecycle states"""

    INITIALIZING = "initializing"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    LEAVING = "leaving"
    DEAD = "dead"


class ClusterState(Enum):
    """Cluster formation states"""

    FORMING = "forming"
    STABLE = "stable"
    DEGRADED = "degraded"
    RECOVERING = "recovering"
    DISSOLVED = "dissolved"


class HealthStatus(Enum):
    """Health check status"""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class NodeConfig:
    """Node configuration"""

    node_id: str
    host: str
    port: int
    heartbeat_interval_ms: int = 1000
    heartbeat_timeout_ms: int = 5000
    health_check_interval_ms: int = 2000
    max_missed_heartbeats: int = 3
    rack_id: Optional[str] = None
    datacenter_id: Optional[str] = None


@dataclass
class ClusterConfig:
    """Cluster configuration"""

    name: str
    min_nodes: int = 1
    max_nodes: int = 1000
    heartbeat_interval_ms: int = 1000
    heartbeat_timeout_ms: int = 5000
    dedup_ttl_ms: int = 3600000  # 1 hour
    incident_max_concurrency: int = 100


# Default configurations
DEFAULT_NODE_CONFIG = {
    "heartbeat_interval_ms": 1000,
    "heartbeat_timeout_ms": 5000,
    "health_check_interval_ms": 2000,
    "max_missed_heartbeats": 3,
}

DEFAULT_CLUSTER_CONFIG = {
    "min_nodes": 1,
    "max_nodes": 1000,
    "heartbeat_interval_ms": 1000,
    "heartbeat_timeout_ms": 5000,
    "dedup_ttl_ms": 3600000,
    "incident_max_concurrency": 100,
}
