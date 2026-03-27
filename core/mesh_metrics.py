"""Prometheus metrics instrumentation for Mesh Directory Coordinator.

Provides standardized metrics collection for monitoring:
- Service availability (up/down)
- Latency histograms
- Error tracking
- Resource usage
- Entry/provider counts
- Consensus health

Can be imported and used by both coordinator and API layer.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
from typing import Any, Callable, Generator, Optional

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        Registry,
        generate_latest,
        CollectorRegistry,
    )

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


class MeshCoordinatorMetrics:
    """Centralized metrics collection for Mesh Coordinator."""

    def __init__(self, registry: Optional[CollectorRegistry] = None):
        """Initialize metrics with optional custom registry."""
        if not PROMETHEUS_AVAILABLE:
            raise ImportError("prometheus_client is required for metrics")

        self.registry = registry or CollectorRegistry()
        self._setup_metrics()
        self._start_time = datetime.now(timezone.utc)

    def _setup_metrics(self) -> None:
        """Set up all Prometheus metrics."""

        # --- Availability & Health ---
        self.up = Gauge(
            "mesh_coordinator_up",
            "Mesh Coordinator availability (1=up, 0=down)",
            registry=self.registry,
        )

        self.last_activity = Gauge(
            "mesh_coordinator_last_activity_seconds",
            "Unix timestamp of last coordinator activity",
            registry=self.registry,
        )

        # --- Entry/Provider Counts ---
        self.total_entries = Gauge(
            "mesh_coordinator_total_entries",
            "Total entries in mesh directory",
            registry=self.registry,
        )

        self.total_providers = Gauge(
            "mesh_coordinator_total_providers",
            "Total unique providers in mesh directory",
            registry=self.registry,
        )

        self.total_capabilities = Gauge(
            "mesh_coordinator_total_capabilities",
            "Total unique capabilities advertised",
            registry=self.registry,
        )

        # --- Requests & Latency ---
        self.requests_total = Counter(
            "mesh_directory_requests_total",
            "Total mesh directory requests",
            ["operation", "status"],
            registry=self.registry,
        )

        self.request_latency = Histogram(
            "mesh_directory_lookup_latency_seconds",
            "Mesh directory lookup latency in seconds",
            ["operation"],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.5, 1.0),
            registry=self.registry,
        )

        # --- Errors ---
        self.errors_total = Counter(
            "mesh_directory_errors_total",
            "Total mesh directory errors",
            ["operation", "error_type"],
            registry=self.registry,
        )

        # --- Directory Operations ---
        self.advertisements_total = Counter(
            "mesh_coordinator_advertisements_total",
            "Total advertisements ingested",
            registry=self.registry,
        )

        self.advertisements_failed = Counter(
            "mesh_coordinator_advertisements_failed",
            "Failed advertisements",
            ["reason"],
            registry=self.registry,
        )

        self.entries_expired = Counter(
            "mesh_coordinator_entries_expired_total",
            "Total expired entries cleaned up",
            registry=self.registry,
        )

        # --- Consensus (if applicable) ---
        self.consensus_lag = Gauge(
            "mesh_consensus_event_log_lag_events",
            "Number of unprocessed events in consensus log",
            registry=self.registry,
        )

        self.duplicate_events = Counter(
            "mesh_consensus_duplicate_events_detected_total",
            "Total duplicate events detected",
            registry=self.registry,
        )

        # --- Resource Usage ---
        self.process_memory_bytes = Gauge(
            "process_resident_memory_bytes",
            "Process resident memory in bytes",
            registry=self.registry,
        )

        self.process_start_time = Gauge(
            "process_start_time_seconds",
            "Unix timestamp when coordinator started",
            registry=self.registry,
        )

        # Set start time
        self.process_start_time.set(self._start_time.timestamp())
        self.up.set(1)  # Default to up

    def record_request(
        self,
        operation: str,
        status: str = "success",
        latency: Optional[float] = None,
    ) -> None:
        """Record a directory request."""
        self.requests_total.labels(operation=operation, status=status).inc()
        if latency is not None:
            self.request_latency.labels(operation=operation).observe(latency)

    def record_error(self, operation: str, error_type: str) -> None:
        """Record an error."""
        self.errors_total.labels(operation=operation, error_type=error_type).inc()

    @contextmanager
    def measure_request(self, operation: str) -> Generator[dict, None, None]:
        """Context manager to measure request latency and handle errors.

        Usage:
            with metrics.measure_request("lookup") as ctx:
                # do work
                ctx["status"] = "success"
        """
        ctx = {"status": "success", "error_type": None}
        start_time = time.time()

        try:
            yield ctx
        except Exception as e:
            ctx["status"] = "error"
            ctx["error_type"] = type(e).__name__
            raise
        finally:
            latency = time.time() - start_time
            self.record_request(
                operation=operation,
                status=ctx["status"],
                latency=latency,
            )
            if ctx["status"] == "error":
                self.record_error(operation, ctx["error_type"])
            self.last_activity.set_to_current_time()

    def update_directory_stats(
        self,
        total_entries: int,
        unique_providers: int,
        unique_capabilities: int,
    ) -> None:
        """Update directory statistics."""
        self.total_entries.set(total_entries)
        self.total_providers.set(unique_providers)
        self.total_capabilities.set(unique_capabilities)

    def record_advertisement(self, success: bool = True, reason: str = "") -> None:
        """Record advertisement ingestion."""
        if success:
            self.advertisements_total.inc()
        else:
            self.advertisements_failed.labels(reason=reason).inc()

    def record_expired_entries(self, count: int) -> None:
        """Record entries that expired and were cleaned up."""
        self.entries_expired.inc(count)

    def set_service_up(self, is_up: bool = True) -> None:
        """Set service availability status."""
        self.up.set(1 if is_up else 0)

    def update_memory(self, memory_bytes: int) -> None:
        """Update memory usage metric."""
        self.process_memory_bytes.set(memory_bytes)

    def set_consensus_lag(self, lag: int) -> None:
        """Update consensus lag."""
        self.consensus_lag.set(lag)

    def record_duplicate_event(self) -> None:
        """Record a duplicate event detection."""
        self.duplicate_events.inc()

    def generate_prometheus(self) -> bytes:
        """Generate Prometheus-format metrics output."""
        return generate_latest(self.registry)


# Global metrics instance (to be initialized in coordinator)
_metrics_instance: Optional[MeshCoordinatorMetrics] = None


def get_metrics() -> MeshCoordinatorMetrics:
    """Get or create the global metrics instance."""
    global _metrics_instance
    if _metrics_instance is None:
        _metrics_instance = MeshCoordinatorMetrics()
    return _metrics_instance


def init_metrics(
    registry: Optional[CollectorRegistry] = None,
) -> MeshCoordinatorMetrics:
    """Initialize the global metrics instance."""
    global _metrics_instance
    _metrics_instance = MeshCoordinatorMetrics(registry=registry)
    return _metrics_instance


def track_operation(operation_name: str) -> Callable:
    """Decorator to track operation latency and errors.

    Usage:
        @track_operation("lookup")
        def lookup_providers(capability_id):
            # implementation
            return providers
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            metrics = get_metrics()
            try:
                with metrics.measure_request(operation_name) as ctx:
                    result = func(*args, **kwargs)
                    ctx["status"] = "success"
                    return result
            except Exception as e:
                ctx["status"] = "error"
                ctx["error_type"] = type(e).__name__
                raise

        return wrapper

    return decorator
