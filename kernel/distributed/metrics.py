"""
Prometheus Metrics for Distributed Autonomy System

This module provides comprehensive metrics export for:
- Cluster state and topology
- Node health and availability
- Leader election and consensus
- Incident routing and distribution
- Cross-cluster deduplication
- Performance and latency

Metrics follow Prometheus naming conventions:
- Counter: _total suffix (cumulative)
- Gauge: no suffix (instantaneous value)
- Histogram: _bucket, _count, _sum (distribution)
- Summary: _count, _sum (quantiles)
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass
from datetime import datetime
import logging

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        Summary,
        CollectorRegistry,
        generate_latest,
        REGISTRY,
    )

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

    # Stub implementations for when prometheus_client is not installed
    class Counter:
        def __init__(self, *args, **kwargs):
            pass

        def inc(self, amount=1):
            pass

        def labels(self, **kwargs):
            return self

    class Gauge:
        def __init__(self, *args, **kwargs):
            pass

        def set(self, value):
            pass

        def inc(self, amount=1):
            pass

        def dec(self, amount=1):
            pass

        def labels(self, **kwargs):
            return self

    class Histogram:
        def __init__(self, *args, **kwargs):
            pass

        def observe(self, value):
            pass

        def labels(self, **kwargs):
            return self

    class Summary:
        def __init__(self, *args, **kwargs):
            pass

        def observe(self, value):
            pass

        def labels(self, **kwargs):
            return self

    class CollectorRegistry:
        pass

    def generate_latest(*args, **kwargs):
        return b""

    REGISTRY = None


logger = logging.getLogger(__name__)


# ============================================================================
# Cluster State Metrics
# ============================================================================

cluster_active_nodes = Gauge(
    "autonomy_cluster_active_nodes",
    "Number of active nodes in cluster",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

cluster_node_states = Gauge(
    "autonomy_cluster_node_states",
    "Count of nodes in each state",
    ["cluster_id", "state"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)
# States: ACTIVE, INACTIVE, UNHEALTHY, LEAVING, DEAD, UNKNOWN

cluster_total_nodes = Gauge(
    "autonomy_cluster_total_nodes",
    "Total number of nodes (including inactive)",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

cluster_health_check_failures_total = Counter(
    "autonomy_cluster_health_check_failures_total",
    "Total health check failures",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

cluster_topology_changes_total = Counter(
    "autonomy_cluster_topology_changes_total",
    "Total topology changes (node join/leave)",
    ["cluster_id", "change_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Node Health Metrics
# ============================================================================

node_heartbeat_age_seconds = Gauge(
    "autonomy_node_heartbeat_age_seconds",
    "Age of last heartbeat from node",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

node_latency_seconds = Gauge(
    "autonomy_node_latency_seconds",
    "Average latency to node",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

node_incident_capacity = Gauge(
    "autonomy_node_incident_capacity",
    "Current incident processing capacity",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

node_memory_usage_bytes = Gauge(
    "autonomy_node_memory_usage_bytes",
    "Current memory usage on node",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

node_cpu_usage_percent = Gauge(
    "autonomy_node_cpu_usage_percent",
    "Current CPU usage on node",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Leader Election Metrics
# ============================================================================

leader_election_total = Counter(
    "autonomy_leader_election_total",
    "Total number of leader elections",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

leader_current = Gauge(
    "autonomy_leader_current",
    "Current leader node ID (1 if this node is leader)",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

leader_lease_ttl_seconds = Gauge(
    "autonomy_leader_lease_ttl_seconds",
    "Time until leader lease expires",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

leader_election_duration_seconds = Histogram(
    "autonomy_leader_election_duration_seconds",
    "Time taken for leader election",
    ["cluster_id"],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

leader_renewal_failures_total = Counter(
    "autonomy_leader_renewal_failures_total",
    "Total failed leader lease renewals",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

leader_election_conflicts_total = Counter(
    "autonomy_leader_election_conflicts_total",
    "Total conflicting election candidates",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Incident Routing Metrics
# ============================================================================

incident_routed_total = Counter(
    "autonomy_incident_routed_total",
    "Total incidents routed to cluster",
    ["cluster_id", "strategy", "status"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)
# Status: SUCCESS, FAILED, NO_CANDIDATES

incident_routing_failures_total = Counter(
    "autonomy_incident_routing_failures_total",
    "Total incident routing failures",
    ["cluster_id", "reason"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)
# Reasons: NO_ACTIVE_NODES, ALL_UNHEALTHY, SELECTION_FAILED, etc.

incident_routing_latency_seconds = Histogram(
    "autonomy_incident_routing_latency_seconds",
    "Time to route incident to node",
    ["cluster_id", "strategy"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

incident_per_node_total = Gauge(
    "autonomy_incident_per_node_total",
    "Total incidents routed to node",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

incident_per_strategy_total = Gauge(
    "autonomy_incident_per_strategy_total",
    "Total incidents by routing strategy",
    ["cluster_id", "strategy"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)
# Strategies: ROUND_ROBIN, LEAST_LOADED, RANDOM, LOCAL_ONLY

incident_routing_strategy_switches_total = Counter(
    "autonomy_incident_routing_strategy_switches_total",
    "Total strategy changes",
    ["cluster_id", "old_strategy", "new_strategy"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Load Balancing Metrics
# ============================================================================

node_load_current = Gauge(
    "autonomy_node_load_current",
    "Current load on node (0.0 to 1.0)",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

node_incidents_processing = Gauge(
    "autonomy_node_incidents_processing",
    "Number of incidents currently processing on node",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

node_queue_depth = Gauge(
    "autonomy_node_queue_depth",
    "Number of incidents queued on node",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

load_imbalance_ratio = Gauge(
    "autonomy_load_imbalance_ratio",
    "Ratio of max to min node load (1.0 = balanced)",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

load_rebalancing_triggered_total = Counter(
    "autonomy_load_rebalancing_triggered_total",
    "Total load rebalancing operations",
    ["cluster_id", "reason"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Deduplication Metrics
# ============================================================================

dedup_cache_entries = Gauge(
    "autonomy_dedup_cache_entries",
    "Current number of dedup cache entries",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

dedup_cache_hits_total = Counter(
    "autonomy_dedup_cache_hits_total",
    "Total dedup cache hits",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

dedup_cache_misses_total = Counter(
    "autonomy_dedup_cache_misses_total",
    "Total dedup cache misses",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

dedup_lookup_latency_seconds = Histogram(
    "autonomy_dedup_lookup_latency_seconds",
    "Dedup lookup latency",
    ["cluster_id"],
    buckets=[0.0001, 0.0005, 0.001, 0.005, 0.01],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

dedup_entries_ttl_expired_total = Counter(
    "autonomy_dedup_entries_ttl_expired_total",
    "Total dedup entries expired by TTL",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

dedup_cache_size_bytes = Gauge(
    "autonomy_dedup_cache_size_bytes",
    "Current size of dedup cache in bytes",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

dedup_duplicate_prevented_total = Counter(
    "autonomy_dedup_duplicate_prevented_total",
    "Total duplicates prevented",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Performance Metrics
# ============================================================================

incident_processing_duration_seconds = Summary(
    "autonomy_incident_processing_duration_seconds",
    "Incident processing duration",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

incident_p99_latency_seconds = Gauge(
    "autonomy_incident_p99_latency_seconds",
    "P99 latency for incident processing",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

throughput_incidents_per_second = Gauge(
    "autonomy_throughput_incidents_per_second",
    "Current throughput in incidents per second",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

cluster_operation_duration_seconds = Histogram(
    "autonomy_cluster_operation_duration_seconds",
    "Cluster operation duration",
    ["operation_type"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Error & Failure Metrics
# ============================================================================

cluster_errors_total = Counter(
    "autonomy_cluster_errors_total",
    "Total errors in cluster",
    ["cluster_id", "error_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

leader_election_failures_total = Counter(
    "autonomy_leader_election_failures_total",
    "Total failed leader elections",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

network_partition_detected_total = Counter(
    "autonomy_network_partition_detected_total",
    "Total network partition detections",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

node_failure_detected_total = Counter(
    "autonomy_node_failure_detected_total",
    "Total node failure detections",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

incident_processing_errors_total = Counter(
    "autonomy_incident_processing_errors_total",
    "Total errors during incident processing",
    ["cluster_id", "node_id", "error_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Health Check Metrics
# ============================================================================

health_checks_performed_total = Counter(
    "autonomy_health_checks_performed_total",
    "Total health checks performed",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

health_checks_passed_total = Counter(
    "autonomy_health_checks_passed_total",
    "Total passed health checks",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

health_checks_failed_total = Counter(
    "autonomy_health_checks_failed_total",
    "Total failed health checks",
    ["cluster_id", "node_id", "failure_reason"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

health_check_latency_seconds = Histogram(
    "autonomy_health_check_latency_seconds",
    "Health check latency",
    ["cluster_id"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

uptime_seconds = Gauge(
    "autonomy_node_uptime_seconds",
    "Node uptime in seconds",
    ["cluster_id", "node_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# JetStream Integration Metrics
# ============================================================================

jetstream_kv_operations_total = Counter(
    "autonomy_jetstream_kv_operations_total",
    "Total JetStream KV operations",
    ["operation_type", "status"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_kv_operation_latency_seconds = Histogram(
    "autonomy_jetstream_kv_operation_latency_seconds",
    "JetStream KV operation latency",
    ["operation_type"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_leader_election_put_failures_total = Counter(
    "autonomy_jetstream_leader_election_put_failures_total",
    "Total failed KV puts during leader election",
    ["cluster_id"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Metric Collection Helper Functions
# ============================================================================


def get_metrics_summary(cluster_id: str) -> Dict[str, Any]:
    """
    Get a summary of current metrics for a cluster.

    Args:
        cluster_id: Cluster identifier

    Returns:
        Dictionary with current metric values
    """
    return {
        "cluster_id": cluster_id,
        "timestamp": datetime.utcnow().isoformat(),
        # Note: In real implementation, would query metric values
        # For now returns structure only
    }


def reset_cluster_metrics(cluster_id: str) -> None:
    """
    Reset all metrics for a cluster (for testing).

    Args:
        cluster_id: Cluster identifier to reset
    """
    logger.info(f"Resetting metrics for cluster {cluster_id}")
    # Note: In real implementation, would reset metric collectors


def export_metrics() -> bytes:
    """
    Export all metrics in Prometheus format.

    Returns:
        Prometheus format metrics as bytes
    """
    if PROMETHEUS_AVAILABLE and REGISTRY:
        return generate_latest(REGISTRY)
    return b""
