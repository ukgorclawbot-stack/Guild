#!/usr/bin/env python3
"""
Metrics Hub - Aggregates metrics from multiple sources for unified observability.

Integrates:
- Mesh coordinator metrics (availability, entry counts, latency)
- Mesh topology metrics (provider churn, capability discovery rates)
- Mesh cost analytics (cost per operation, SLA compliance)
- Performance monitor (component latencies, error rates)
- Pipeline state machine (execution metrics)

Exports all aggregated metrics to Prometheus.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
import logging
from contextlib import contextmanager

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        CollectorRegistry,
        generate_latest,
    )

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class MetricsSnapshot:
    """Point-in-time snapshot of all metrics."""

    timestamp: float
    coordinator_up: bool
    total_entries: int
    unique_providers: int
    unique_capabilities: int
    provider_churn_rate: float
    capability_discovery_rate: float
    avg_request_latency_ms: float
    error_rate_percent: float
    memory_bytes: int

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "timestamp": self.timestamp,
            "coordinator_up": self.coordinator_up,
            "total_entries": self.total_entries,
            "unique_providers": self.unique_providers,
            "unique_capabilities": self.unique_capabilities,
            "provider_churn_rate": self.provider_churn_rate,
            "capability_discovery_rate": self.capability_discovery_rate,
            "avg_request_latency_ms": self.avg_request_latency_ms,
            "error_rate_percent": self.error_rate_percent,
            "memory_bytes": self.memory_bytes,
        }


class MetricsHub:
    """Aggregates metrics from multiple sources."""

    def __init__(self, registry: Optional[CollectorRegistry] = None):
        """Initialize metrics hub.

        Args:
            registry: Optional custom Prometheus registry
        """
        if not PROMETHEUS_AVAILABLE:
            logger.warning("prometheus_client not available, metrics disabled")
            self.registry = None
            self.metrics_available = False
            return

        self.registry = registry or CollectorRegistry()
        self.metrics_available = True
        self._start_time = datetime.now(timezone.utc).timestamp()
        self._setup_metrics()

    def _setup_metrics(self) -> None:
        """Set up aggregated metrics."""
        if not self.metrics_available:
            return

        # --- Topology Metrics ---
        self.provider_churn_rate = Gauge(
            "mesh_provider_churn_rate",
            "Provider churn rate (joins + leaves per minute)",
            registry=self.registry,
        )

        self.provider_joins_total = Counter(
            "mesh_provider_joins_total",
            "Total provider joins",
            registry=self.registry,
        )

        self.provider_leaves_total = Counter(
            "mesh_provider_leaves_total",
            "Total provider leaves",
            registry=self.registry,
        )

        self.capability_discovery_rate = Gauge(
            "mesh_capability_discovery_rate",
            "Capability discovery rate (discoveries per minute)",
            registry=self.registry,
        )

        self.capability_discoveries_total = Counter(
            "mesh_capability_discoveries_total",
            "Total capability discoveries",
            registry=self.registry,
        )

        # --- Aggregated Health ---
        self.mesh_health_score = Gauge(
            "mesh_health_score",
            "Overall mesh health score (0-100)",
            registry=self.registry,
        )

        self.provider_availability = Gauge(
            "mesh_provider_availability_percent",
            "Provider availability percentage",
            registry=self.registry,
        )

        self.capability_coverage = Gauge(
            "mesh_capability_coverage_percent",
            "Capability coverage percentage",
            registry=self.registry,
        )

        # --- Cost Metrics ---
        self.cost_per_operation_cents = Gauge(
            "mesh_cost_per_operation_cents",
            "Average cost per operation in cents",
            registry=self.registry,
        )

        self.sla_compliance_percent = Gauge(
            "mesh_sla_compliance_percent",
            "SLA compliance percentage",
            registry=self.registry,
        )

        self.monthly_budget_cents = Gauge(
            "mesh_monthly_budget_cents",
            "Monthly budget in cents",
            registry=self.registry,
        )

        self.monthly_spend_cents = Gauge(
            "mesh_monthly_spend_cents",
            "Current monthly spend in cents",
            registry=self.registry,
        )

        # --- Latency Aggregates ---
        self.p50_latency_ms = Gauge(
            "mesh_p50_latency_ms",
            "P50 latency in milliseconds",
            registry=self.registry,
        )

        self.p95_latency_ms = Gauge(
            "mesh_p95_latency_ms",
            "P95 latency in milliseconds",
            registry=self.registry,
        )

        self.p99_latency_ms = Gauge(
            "mesh_p99_latency_ms",
            "P99 latency in milliseconds",
            registry=self.registry,
        )

        # --- Error Tracking ---
        self.error_rate_percent = Gauge(
            "mesh_error_rate_percent",
            "Error rate percentage",
            registry=self.registry,
        )

        self.errors_by_type = Counter(
            "mesh_errors_total",
            "Total errors by type",
            ["error_type"],
            registry=self.registry,
        )

    def record_provider_join(self, provider_key: str) -> None:
        """Record provider join event."""
        if self.metrics_available:
            self.provider_joins_total.inc()
            logger.debug(f"Recorded provider join: {provider_key}")

    def record_provider_leave(self, provider_key: str) -> None:
        """Record provider leave event."""
        if self.metrics_available:
            self.provider_leaves_total.inc()
            logger.debug(f"Recorded provider leave: {provider_key}")

    def record_capability_discovery(self, capability_id: str) -> None:
        """Record capability discovery."""
        if self.metrics_available:
            self.capability_discoveries_total.inc()
            logger.debug(f"Recorded capability discovery: {capability_id}")

    def record_error(self, error_type: str) -> None:
        """Record error by type."""
        if self.metrics_available:
            self.errors_by_type.labels(error_type=error_type).inc()

    def update_topology_metrics(
        self,
        churn_rate: float,
        discovery_rate: float,
        health_score: float,
        provider_availability: float,
        capability_coverage: float,
    ) -> None:
        """Update topology-related metrics.

        Args:
            churn_rate: Provider churn rate (joins + leaves per minute)
            discovery_rate: Capability discovery rate (discoveries per minute)
            health_score: Overall mesh health (0-100)
            provider_availability: Provider availability percentage (0-100)
            capability_coverage: Capability coverage percentage (0-100)
        """
        if not self.metrics_available:
            return

        self.provider_churn_rate.set(churn_rate)
        self.capability_discovery_rate.set(discovery_rate)
        self.mesh_health_score.set(health_score)
        self.provider_availability.set(provider_availability)
        self.capability_coverage.set(capability_coverage)

        logger.debug(
            f"Updated topology metrics: "
            f"churn={churn_rate:.2f}, discovery={discovery_rate:.2f}, "
            f"health={health_score:.1f}, availability={provider_availability:.1f}%"
        )

    def update_cost_metrics(
        self,
        cost_per_op_cents: float,
        sla_compliance: float,
        monthly_budget_cents: int,
        monthly_spend_cents: int,
    ) -> None:
        """Update cost-related metrics.

        Args:
            cost_per_op_cents: Average cost per operation in cents
            sla_compliance: SLA compliance percentage (0-100)
            monthly_budget_cents: Monthly budget in cents
            monthly_spend_cents: Current monthly spend in cents
        """
        if not self.metrics_available:
            return

        self.cost_per_operation_cents.set(cost_per_op_cents)
        self.sla_compliance_percent.set(sla_compliance)
        self.monthly_budget_cents.set(monthly_budget_cents)
        self.monthly_spend_cents.set(monthly_spend_cents)

        logger.debug(
            f"Updated cost metrics: "
            f"cost_per_op={cost_per_op_cents:.2f}c, sla={sla_compliance:.1f}%, "
            f"budget={monthly_budget_cents}c, spend={monthly_spend_cents}c"
        )

    def update_latency_metrics(
        self,
        p50_ms: float,
        p95_ms: float,
        p99_ms: float,
    ) -> None:
        """Update latency percentile metrics.

        Args:
            p50_ms: P50 latency in milliseconds
            p95_ms: P95 latency in milliseconds
            p99_ms: P99 latency in milliseconds
        """
        if not self.metrics_available:
            return

        self.p50_latency_ms.set(p50_ms)
        self.p95_latency_ms.set(p95_ms)
        self.p99_latency_ms.set(p99_ms)

        logger.debug(
            f"Updated latency metrics: "
            f"p50={p50_ms:.2f}ms, p95={p95_ms:.2f}ms, p99={p99_ms:.2f}ms"
        )

    def update_error_rate(self, error_rate_percent: float) -> None:
        """Update error rate metric.

        Args:
            error_rate_percent: Error rate as percentage (0-100)
        """
        if self.metrics_available:
            self.error_rate_percent.set(error_rate_percent)
            logger.debug(f"Updated error rate: {error_rate_percent:.2f}%")

    def get_metrics_text(self) -> str:
        """Get all metrics in Prometheus text format.

        Returns:
            Prometheus metrics text
        """
        if not self.metrics_available:
            return ""

        return generate_latest(self.registry).decode("utf-8")

    def create_snapshot(
        self,
        coordinator_up: bool,
        total_entries: int,
        unique_providers: int,
        unique_capabilities: int,
        provider_churn_rate: float,
        capability_discovery_rate: float,
        avg_request_latency_ms: float,
        error_rate_percent: float,
        memory_bytes: int,
    ) -> MetricsSnapshot:
        """Create a snapshot of current metrics.

        Returns:
            MetricsSnapshot with current values
        """
        return MetricsSnapshot(
            timestamp=datetime.now(timezone.utc).timestamp(),
            coordinator_up=coordinator_up,
            total_entries=total_entries,
            unique_providers=unique_providers,
            unique_capabilities=unique_capabilities,
            provider_churn_rate=provider_churn_rate,
            capability_discovery_rate=capability_discovery_rate,
            avg_request_latency_ms=avg_request_latency_ms,
            error_rate_percent=error_rate_percent,
            memory_bytes=memory_bytes,
        )


# Global singleton instance
_METRICS_HUB_INSTANCE = None


def get_metrics_hub() -> MetricsHub:
    """Get singleton metrics hub instance."""
    global _METRICS_HUB_INSTANCE
    if _METRICS_HUB_INSTANCE is None:
        _METRICS_HUB_INSTANCE = MetricsHub()
    return _METRICS_HUB_INSTANCE


def reset_metrics_hub() -> None:
    """Reset singleton (mainly for testing)."""
    global _METRICS_HUB_INSTANCE
    _METRICS_HUB_INSTANCE = None
