"""
Grafana Dashboard Definitions for Distributed Autonomy

Provides pre-built Grafana dashboard JSON configurations for monitoring
distributed autonomy clusters, incident distribution, and performance metrics.

Dashboards:
1. Cluster Overview - Node status, health, leader info
2. Incident Distribution - Routing rates, latency, strategy usage
3. Performance - Throughput, deduplication, P99 latency
"""

import json
from typing import Dict, Any


def create_cluster_overview_dashboard() -> Dict[str, Any]:
    """Create Grafana dashboard for cluster overview

    Displays:
    - Active nodes count
    - Node state distribution
    - Current leader
    - Health check success rate
    - Node latencies
    """
    return {
        "dashboard": {
            "title": "Distributed Autonomy - Cluster Overview",
            "description": "Real-time monitoring of distributed autonomy cluster health and state",
            "tags": ["distributed-autonomy", "cluster"],
            "timezone": "browser",
            "panels": [
                {
                    "id": 1,
                    "title": "Active Nodes",
                    "type": "stat",
                    "targets": [
                        {
                            "expr": 'autonomy_cluster_active_nodes{cluster_id="$cluster_id"}',
                            "legendFormat": "Active Nodes",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 6, "x": 0, "y": 0},
                },
                {
                    "id": 2,
                    "title": "Node States",
                    "type": "piechart",
                    "targets": [
                        {
                            "expr": 'sum by (state) (autonomy_node_state{cluster_id="$cluster_id"})',
                            "legendFormat": "{{ state }}",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 6, "x": 6, "y": 0},
                },
                {
                    "id": 3,
                    "title": "Current Leader",
                    "type": "stat",
                    "targets": [
                        {
                            "expr": 'autonomy_leader_current{cluster_id="$cluster_id"}',
                            "legendFormat": "Leader",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 6, "x": 12, "y": 0},
                },
                {
                    "id": 4,
                    "title": "Health Check Success Rate",
                    "type": "gauge",
                    "targets": [
                        {
                            "expr": '(autonomy_health_checks_total{cluster_id="$cluster_id",result="success"} / autonomy_health_checks_total{cluster_id="$cluster_id"}) * 100',
                            "legendFormat": "Success Rate",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 6, "x": 18, "y": 0},
                    "fieldConfig": {
                        "defaults": {
                            "max": 100,
                            "min": 0,
                            "unit": "percent",
                        }
                    },
                },
                {
                    "id": 5,
                    "title": "Node Latencies",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'autonomy_node_latency_seconds{cluster_id="$cluster_id"}',
                            "legendFormat": "{{ node_id }}",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 0, "y": 8},
                },
                {
                    "id": 6,
                    "title": "Leader Elections",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'increase(autonomy_leader_elections_total{cluster_id="$cluster_id"}[5m])',
                            "legendFormat": "Elections",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 12, "y": 8},
                },
            ],
            "refresh": "30s",
            "templating": {
                "list": [
                    {
                        "name": "cluster_id",
                        "type": "query",
                        "query": "label_values(autonomy_cluster_active_nodes, cluster_id)",
                        "current": {"text": "All", "value": ""},
                    }
                ]
            },
        }
    }


def create_incident_distribution_dashboard() -> Dict[str, Any]:
    """Create Grafana dashboard for incident distribution

    Displays:
    - Incidents routed per minute
    - Routing latency (P50, P95, P99)
    - Incidents per strategy
    - Failed routing count
    - Incident spike detection
    """
    return {
        "dashboard": {
            "title": "Distributed Autonomy - Incident Distribution",
            "description": "Monitoring incident routing, latency, and distribution strategies",
            "tags": ["distributed-autonomy", "incidents"],
            "timezone": "browser",
            "panels": [
                {
                    "id": 1,
                    "title": "Incidents Routed Rate",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'rate(autonomy_incidents_routed_total{cluster_id="$cluster_id"}[1m])',
                            "legendFormat": "Routed/min",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0},
                },
                {
                    "id": 2,
                    "title": "Routing Latency Percentiles",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'histogram_quantile(0.50, autonomy_incident_routing_duration_seconds{cluster_id="$cluster_id"})',
                            "legendFormat": "P50",
                        },
                        {
                            "expr": 'histogram_quantile(0.95, autonomy_incident_routing_duration_seconds{cluster_id="$cluster_id"})',
                            "legendFormat": "P95",
                        },
                        {
                            "expr": 'histogram_quantile(0.99, autonomy_incident_routing_duration_seconds{cluster_id="$cluster_id"})',
                            "legendFormat": "P99",
                        },
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0},
                },
                {
                    "id": 3,
                    "title": "Incidents by Strategy",
                    "type": "barchart",
                    "targets": [
                        {
                            "expr": 'sum by (strategy) (autonomy_incidents_by_strategy_total{cluster_id="$cluster_id"})',
                            "legendFormat": "{{ strategy }}",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 0, "y": 8},
                },
                {
                    "id": 4,
                    "title": "Failed Routing Events",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'rate(autonomy_incident_routing_failures_total{cluster_id="$cluster_id"}[1m])',
                            "legendFormat": "Failed/min",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 12, "y": 8},
                },
                {
                    "id": 5,
                    "title": "Incidents per Node",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'sum by (node_id) (autonomy_incidents_per_node_total{cluster_id="$cluster_id"})',
                            "legendFormat": "{{ node_id }}",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 0, "y": 16},
                },
                {
                    "id": 6,
                    "title": "Incident Distribution Heatmap",
                    "type": "heatmap",
                    "targets": [
                        {
                            "expr": 'histogram_quantile(1, sum(rate(autonomy_incident_routing_duration_seconds_bucket{cluster_id="$cluster_id"}[5m])) by (le))',
                            "legendFormat": "Max Latency",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 12, "y": 16},
                },
            ],
            "refresh": "30s",
            "templating": {
                "list": [
                    {
                        "name": "cluster_id",
                        "type": "query",
                        "query": "label_values(autonomy_incidents_routed_total, cluster_id)",
                        "current": {"text": "All", "value": ""},
                    }
                ]
            },
        }
    }


def create_performance_dashboard() -> Dict[str, Any]:
    """Create Grafana dashboard for performance metrics

    Displays:
    - Throughput (incidents/sec)
    - Deduplication cache hit rate
    - Dedup lookup latency
    - Overall P99 latency
    - Memory usage
    - CPU usage
    """
    return {
        "dashboard": {
            "title": "Distributed Autonomy - Performance",
            "description": "System performance metrics including throughput, dedup, and latency",
            "tags": ["distributed-autonomy", "performance"],
            "timezone": "browser",
            "panels": [
                {
                    "id": 1,
                    "title": "Throughput (Incidents/sec)",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'rate(autonomy_incidents_routed_total{cluster_id="$cluster_id"}[1m])',
                            "legendFormat": "Throughput",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0},
                },
                {
                    "id": 2,
                    "title": "Dedup Cache Hit Rate",
                    "type": "gauge",
                    "targets": [
                        {
                            "expr": '(autonomy_dedup_cache_hits_total{cluster_id="$cluster_id"} / (autonomy_dedup_cache_hits_total{cluster_id="$cluster_id"} + autonomy_dedup_cache_misses_total{cluster_id="$cluster_id"})) * 100',
                            "legendFormat": "Hit Rate",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 6, "x": 12, "y": 0},
                    "fieldConfig": {
                        "defaults": {
                            "max": 100,
                            "min": 0,
                            "unit": "percent",
                        }
                    },
                },
                {
                    "id": 3,
                    "title": "Dedup Cache Size",
                    "type": "stat",
                    "targets": [
                        {
                            "expr": 'autonomy_dedup_cache_size_bytes{cluster_id="$cluster_id"}',
                            "legendFormat": "Cache Size",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 6, "x": 18, "y": 0},
                    "fieldConfig": {"defaults": {"unit": "bytes"}},
                },
                {
                    "id": 4,
                    "title": "Dedup Lookup Latency",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'histogram_quantile(0.99, autonomy_dedup_lookup_duration_seconds{cluster_id="$cluster_id"})',
                            "legendFormat": "P99",
                        },
                        {
                            "expr": 'histogram_quantile(0.95, autonomy_dedup_lookup_duration_seconds{cluster_id="$cluster_id"})',
                            "legendFormat": "P95",
                        },
                        {
                            "expr": 'histogram_quantile(0.50, autonomy_dedup_lookup_duration_seconds{cluster_id="$cluster_id"})',
                            "legendFormat": "P50",
                        },
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 0, "y": 8},
                },
                {
                    "id": 5,
                    "title": "Overall P99 Latency",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'histogram_quantile(0.99, autonomy_operation_duration_seconds{cluster_id="$cluster_id"})',
                            "legendFormat": "Operation P99",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 12, "y": 8},
                },
                {
                    "id": 6,
                    "title": "Memory Usage",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'autonomy_memory_usage_bytes{cluster_id="$cluster_id"}',
                            "legendFormat": "Memory",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 0, "y": 16},
                    "fieldConfig": {"defaults": {"unit": "bytes"}},
                },
                {
                    "id": 7,
                    "title": "CPU Usage",
                    "type": "timeseries",
                    "targets": [
                        {
                            "expr": 'rate(autonomy_cpu_seconds_total{cluster_id="$cluster_id"}[1m])',
                            "legendFormat": "CPU",
                        }
                    ],
                    "gridPos": {"h": 8, "w": 12, "x": 12, "y": 16},
                },
            ],
            "refresh": "30s",
            "templating": {
                "list": [
                    {
                        "name": "cluster_id",
                        "type": "query",
                        "query": "label_values(autonomy_incidents_routed_total, cluster_id)",
                        "current": {"text": "All", "value": ""},
                    }
                ]
            },
        }
    }


def export_dashboards_json() -> Dict[str, Any]:
    """Export all dashboards as JSON"""
    return {
        "cluster_overview": create_cluster_overview_dashboard(),
        "incident_distribution": create_incident_distribution_dashboard(),
        "performance": create_performance_dashboard(),
    }
