#!/usr/bin/env python3
"""
Custom Metrics Registry - Allows application teams to submit custom metrics.

Enables:
- Business-level signal collection (conversion rates, processing latency, etc.)
- Custom gauge/counter/histogram submission via REST API
- Automatic TTL (time-to-live) expiration for stale metrics
- Schema validation for submitted metrics
- Integration with Prometheus for unified observability

Phase 2B Tier 1: Foundation for fine-grained anomaly detection
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List
from enum import Enum
import json
import logging
from abc import ABC, abstractmethod

try:
    from prometheus_client import Gauge, Counter, Histogram, CollectorRegistry

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

logger = logging.getLogger(__name__)


class MetricType(str, Enum):
    """Supported custom metric types."""

    GAUGE = "gauge"
    COUNTER = "counter"
    HISTOGRAM = "histogram"


@dataclass
class CustomMetricSchema:
    """Schema for custom metric submission validation."""

    metric_name: str
    metric_type: MetricType
    value: float
    labels: Dict[str, str] = field(default_factory=dict)
    help_text: Optional[str] = None
    unit: Optional[str] = None  # e.g., "ms", "requests", "bytes"

    def validate(self) -> tuple[bool, Optional[str]]:
        """Validate metric schema.

        Returns:
            (is_valid, error_message)
        """
        # Check metric name format
        if not self.metric_name or not isinstance(self.metric_name, str):
            return False, "metric_name must be non-empty string"

        if not self.metric_name.replace("_", "").isalnum():
            return False, "metric_name must contain only alphanumeric and underscore"

        if self.metric_name[0].isdigit():
            return False, "metric_name cannot start with digit"

        # Check value is numeric
        try:
            float(self.value)
        except (ValueError, TypeError):
            return False, "value must be numeric"

        # Check labels are key-value strings
        if not isinstance(self.labels, dict):
            return False, "labels must be dictionary of strings"

        for k, v in self.labels.items():
            if not isinstance(k, str) or not isinstance(v, str):
                return False, "label keys and values must be strings"

        # Limit labels to prevent cardinality explosion
        if len(self.labels) > 10:
            return False, "maximum 10 labels allowed per metric"

        return True, None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class CustomMetricEntry:
    """Entry in custom metrics registry with TTL tracking."""

    schema: CustomMetricSchema
    created_at: float  # Unix timestamp
    ttl_seconds: int  # Seconds until expiration
    prometheus_metric: Optional[Any] = None  # Prometheus metric object

    def is_expired(self, now: Optional[float] = None) -> bool:
        """Check if metric has expired."""
        if now is None:
            now = datetime.now(timezone.utc).timestamp()

        age = now - self.created_at
        return age > self.ttl_seconds

    def time_to_live(self, now: Optional[float] = None) -> float:
        """Get remaining TTL in seconds."""
        if now is None:
            now = datetime.now(timezone.utc).timestamp()

        age = now - self.created_at
        remaining = self.ttl_seconds - age
        return max(0.0, remaining)


class CustomMetricsRegistry:
    """Registry for custom metrics submitted by application teams."""

    DEFAULT_TTL_SECONDS = 3600  # 1 hour
    MAX_METRICS = 1000
    CLEANUP_INTERVAL_SECONDS = 300  # 5 minutes

    def __init__(self, prometheus_registry: Optional[CollectorRegistry] = None):
        """Initialize custom metrics registry.

        Args:
            prometheus_registry: Optional custom Prometheus registry
        """
        self.prometheus_registry = (
            prometheus_registry or CollectorRegistry() if PROMETHEUS_AVAILABLE else None
        )
        self.metrics: Dict[str, CustomMetricEntry] = {}
        self.last_cleanup = datetime.now(timezone.utc).timestamp()
        self.metrics_available = PROMETHEUS_AVAILABLE

        if not self.metrics_available:
            logger.warning("prometheus_client not available, custom metrics disabled")

    def submit_metric(
        self,
        metric_name: str,
        metric_type: MetricType | str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
        ttl_seconds: Optional[int] = None,
        help_text: Optional[str] = None,
        unit: Optional[str] = None,
    ) -> tuple[bool, Optional[str]]:
        """Submit a custom metric.

        Args:
            metric_name: Name of metric (alphanumeric + underscore)
            metric_type: Type of metric (gauge, counter, histogram)
            value: Numeric value
            labels: Optional dictionary of label key-value pairs
            ttl_seconds: Time-to-live before automatic expiration (default: 1 hour)
            help_text: Optional help/description text
            unit: Optional unit (ms, bytes, requests, etc.)

        Returns:
            (success, error_message)
        """
        if not self.metrics_available:
            return False, "Custom metrics unavailable (prometheus_client not installed)"

        # Cleanup expired metrics periodically
        self._cleanup_if_needed()

        # Check capacity
        if len(self.metrics) >= self.MAX_METRICS:
            return False, f"Registry full: maximum {self.MAX_METRICS} metrics allowed"

        # Normalize metric type
        if isinstance(metric_type, str):
            try:
                metric_type = MetricType(metric_type.lower())
            except ValueError:
                return (
                    False,
                    f"Invalid metric_type: {metric_type}. Must be gauge, counter, or histogram",
                )

        # Create and validate schema
        schema = CustomMetricSchema(
            metric_name=metric_name,
            metric_type=metric_type,
            value=value,
            labels=labels or {},
            help_text=help_text,
            unit=unit,
        )

        is_valid, error = schema.validate()
        if not is_valid:
            return False, error

        # Create metric entry
        ttl = ttl_seconds or self.DEFAULT_TTL_SECONDS
        entry = CustomMetricEntry(
            schema=schema,
            created_at=datetime.now(timezone.utc).timestamp(),
            ttl_seconds=ttl,
        )

        # Create Prometheus metric if registry available
        if self.prometheus_registry:
            prom_metric = self._create_prometheus_metric(schema, entry)
            if prom_metric:
                entry.prometheus_metric = prom_metric

        # Store in registry
        self.metrics[metric_name] = entry

        logger.debug(
            f"Submitted custom metric: {metric_name} ({metric_type.value}) = {value}"
        )
        return True, None

    def _create_prometheus_metric(
        self, schema: CustomMetricSchema, entry: CustomMetricEntry
    ) -> Optional[Any]:
        """Create Prometheus metric object."""
        try:
            help_text = schema.help_text or f"Custom metric: {schema.metric_name}"

            if schema.metric_type == MetricType.GAUGE:
                metric = Gauge(
                    schema.metric_name,
                    help_text,
                    labelnames=list(schema.labels.keys()),
                    registry=self.prometheus_registry,
                )
                # Set initial value
                if schema.labels:
                    metric.labels(**schema.labels).set(schema.value)
                else:
                    metric.set(schema.value)
                return metric

            elif schema.metric_type == MetricType.COUNTER:
                metric = Counter(
                    schema.metric_name,
                    help_text,
                    labelnames=list(schema.labels.keys()),
                    registry=self.prometheus_registry,
                )
                # Increment counter
                if schema.labels:
                    metric.labels(**schema.labels).inc(schema.value)
                else:
                    metric.inc(schema.value)
                return metric

            elif schema.metric_type == MetricType.HISTOGRAM:
                metric = Histogram(
                    schema.metric_name,
                    help_text,
                    labelnames=list(schema.labels.keys()),
                    registry=self.prometheus_registry,
                )
                # Observe value
                if schema.labels:
                    metric.labels(**schema.labels).observe(schema.value)
                else:
                    metric.observe(schema.value)
                return metric

        except Exception as e:
            logger.error(
                f"Failed to create Prometheus metric {schema.metric_name}: {e}"
            )
            return None

    def get_metric(self, metric_name: str) -> Optional[CustomMetricEntry]:
        """Get a custom metric entry by name.

        Args:
            metric_name: Name of metric

        Returns:
            CustomMetricEntry or None if not found/expired
        """
        entry = self.metrics.get(metric_name)

        if entry and entry.is_expired():
            del self.metrics[metric_name]
            return None

        return entry

    def list_metrics(self) -> List[Dict[str, Any]]:
        """List all active custom metrics.

        Returns:
            List of metric dicts with metadata
        """
        self._cleanup_if_needed()

        result = []
        for name, entry in self.metrics.items():
            if not entry.is_expired():
                result.append(
                    {
                        "metric_name": name,
                        "metric_type": entry.schema.metric_type.value,
                        "value": entry.schema.value,
                        "labels": entry.schema.labels,
                        "unit": entry.schema.unit,
                        "created_at": datetime.fromtimestamp(
                            entry.created_at, tz=timezone.utc
                        ).isoformat(),
                        "ttl_remaining_seconds": int(entry.time_to_live()),
                        "help_text": entry.schema.help_text,
                    }
                )

        return result

    def delete_metric(self, metric_name: str) -> bool:
        """Delete a custom metric.

        Args:
            metric_name: Name of metric to delete

        Returns:
            True if deleted, False if not found
        """
        if metric_name in self.metrics:
            del self.metrics[metric_name]
            logger.debug(f"Deleted custom metric: {metric_name}")
            return True
        return False

    def _cleanup_if_needed(self) -> None:
        """Clean up expired metrics if interval elapsed."""
        now = datetime.now(timezone.utc).timestamp()

        if (now - self.last_cleanup) < self.CLEANUP_INTERVAL_SECONDS:
            return

        # Clean up expired entries
        expired = [
            name for name, entry in self.metrics.items() if entry.is_expired(now)
        ]
        for name in expired:
            del self.metrics[name]

        if expired:
            logger.debug(f"Cleaned up {len(expired)} expired custom metrics")

        self.last_cleanup = now

    def cleanup(self) -> int:
        """Force cleanup of all expired metrics.

        Returns:
            Number of metrics removed
        """
        now = datetime.now(timezone.utc).timestamp()
        expired = [
            name for name, entry in self.metrics.items() if entry.is_expired(now)
        ]

        for name in expired:
            del self.metrics[name]

        self.last_cleanup = now
        return len(expired)

    def get_stats(self) -> Dict[str, Any]:
        """Get registry statistics.

        Returns:
            Dictionary with stats
        """
        self._cleanup_if_needed()

        metrics_by_type = {}
        for entry in self.metrics.values():
            mtype = entry.schema.metric_type.value
            metrics_by_type[mtype] = metrics_by_type.get(mtype, 0) + 1

        return {
            "total_metrics": len(self.metrics),
            "max_capacity": self.MAX_METRICS,
            "capacity_used_percent": round(
                100 * len(self.metrics) / self.MAX_METRICS, 1
            ),
            "metrics_by_type": metrics_by_type,
            "metrics_available": self.metrics_available,
            "last_cleanup": datetime.fromtimestamp(
                self.last_cleanup, tz=timezone.utc
            ).isoformat(),
        }


# Global singleton instance
_custom_metrics_registry: Optional[CustomMetricsRegistry] = None


def get_custom_metrics_registry(
    prometheus_registry: Optional[CollectorRegistry] = None,
) -> CustomMetricsRegistry:
    """Get or create the global custom metrics registry.

    Args:
        prometheus_registry: Optional custom Prometheus registry

    Returns:
        CustomMetricsRegistry instance
    """
    global _custom_metrics_registry

    if _custom_metrics_registry is None:
        _custom_metrics_registry = CustomMetricsRegistry(prometheus_registry)

    return _custom_metrics_registry
