"""
Distributed Autonomy Module

Phase 5: Distributed Autonomy with JetStream-based coordination.

Enables multi-node autonomy platforms with:
- Dynamic node discovery and cluster formation
- JetStream-based leader election
- Distributed incident delegation across nodes
- Cross-cluster deduplication
- Multi-node incident coordination with failure recovery
"""

from .cluster import ClusterMembership, NodeRegistry
from .constants import NodeState, ClusterState
from .exceptions import DistributedError, ClusterError, LeaderElectionError
from .health import HeartbeatMonitor, HealthChecker
from .jetstream_integration import JetStreamClient, JetStreamConfig
from .leader_election import LeaderElection, LeaderLease, LeaderCandidate
from .metrics_collector import MetricsCollector, MetricEvent, MetricEventType
from .api import DistributedAutonomyAPI

__all__ = [
    "ClusterMembership",
    "NodeRegistry",
    "NodeState",
    "ClusterState",
    "DistributedError",
    "ClusterError",
    "LeaderElectionError",
    "HeartbeatMonitor",
    "HealthChecker",
    "JetStreamClient",
    "JetStreamConfig",
    "LeaderElection",
    "LeaderLease",
    "LeaderCandidate",
    "MetricsCollector",
    "MetricEvent",
    "MetricEventType",
    "DistributedAutonomyAPI",
]
