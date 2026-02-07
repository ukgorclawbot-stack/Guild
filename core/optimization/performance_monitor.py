"""
Performance monitoring framework for AAS optimization initiative.

This module provides comprehensive performance monitoring capabilities including:
- Real-time metric collection
- Historical trend analysis
- Performance baseline establishment
- Anomaly detection
"""

import asyncio
import json
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
import psutil
import threading
from collections import defaultdict, deque
import statistics


@dataclass
class PerformanceMetrics:
    """Performance metrics data model."""

    component_id: str
    timestamp: datetime
    cpu_usage: float
    memory_usage: float
    network_latency: float
    throughput: float
    error_rate: float
    cache_hit_rate: float
    custom_metrics: Dict[str, float] = None

    def __post_init__(self):
        if self.custom_metrics is None:
            self.custom_metrics = {}


class PerformanceMonitor:
    """
    Comprehensive performance monitoring system for AAS optimization.

    Collects metrics on communication latency, resource usage, and throughput
    as required by Requirements 5.1.
    """

    def __init__(self, storage_path: str = "artifacts/optimization/metrics"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # Metric storage
        self.metrics_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=10000)
        )
        self.baselines: Dict[str, Dict[str, float]] = {}
        self.thresholds: Dict[str, Dict[str, float]] = {}

        # Monitoring state
        self.is_monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.collection_interval = 5.0  # seconds

        # Registered components
        self.components: Dict[str, Dict[str, Any]] = {}

        # Custom metric collectors
        self.custom_collectors: Dict[str, Callable] = {}

        # Load existing data
        self._load_baselines()
        self._load_thresholds()

    def register_component(self, component_id: str, metadata: Dict[str, Any] = None):
        """Register a component for monitoring."""
        self.components[component_id] = {
            "registered_at": datetime.now(timezone.utc),
            "metadata": metadata or {},
            "last_seen": None,
        }

    def register_custom_collector(self, metric_name: str, collector_func: Callable):
        """Register a custom metric collector function."""
        self.custom_collectors[metric_name] = collector_func

    def collect_system_metrics(self) -> Dict[str, float]:
        """Collect system-level performance metrics."""
        try:
            # CPU and memory
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()

            # Network (basic)
            network = psutil.net_io_counters()

            # Disk I/O
            disk = psutil.disk_io_counters()

            return {
                "cpu_usage": cpu_percent,
                "memory_usage": memory.percent,
                "memory_available_gb": memory.available / (1024**3),
                "network_bytes_sent": network.bytes_sent if network else 0,
                "network_bytes_recv": network.bytes_recv if network else 0,
                "disk_read_bytes": disk.read_bytes if disk else 0,
                "disk_write_bytes": disk.write_bytes if disk else 0,
            }
        except Exception as e:
            print(f"Error collecting system metrics: {e}")
            return {}

    def collect_component_metrics(self, component_id: str) -> PerformanceMetrics:
        """Collect metrics for a specific component."""
        timestamp = datetime.now(timezone.utc)

        # Get system metrics
        system_metrics = self.collect_system_metrics()

        # Collect custom metrics
        custom_metrics = {}
        for metric_name, collector in self.custom_collectors.items():
            try:
                custom_metrics[metric_name] = collector(component_id)
            except Exception as e:
                print(f"Error collecting custom metric {metric_name}: {e}")
                custom_metrics[metric_name] = 0.0

        # Create performance metrics object
        metrics = PerformanceMetrics(
            component_id=component_id,
            timestamp=timestamp,
            cpu_usage=system_metrics.get("cpu_usage", 0.0),
            memory_usage=system_metrics.get("memory_usage", 0.0),
            network_latency=custom_metrics.get("network_latency", 0.0),
            throughput=custom_metrics.get("throughput", 0.0),
            error_rate=custom_metrics.get("error_rate", 0.0),
            cache_hit_rate=custom_metrics.get("cache_hit_rate", 0.0),
            custom_metrics=custom_metrics,
        )

        # Store metrics
        self.metrics_history[component_id].append(metrics)
        self.components[component_id]["last_seen"] = timestamp

        return metrics

    def establish_baseline(self, component_id: str, duration_minutes: int = 10):
        """
        Establish performance baseline for a component.

        Collects metrics over the specified duration and calculates baseline values.
        """
        print(
            f"Establishing baseline for {component_id} over {duration_minutes} minutes..."
        )

        baseline_metrics = []
        start_time = time.time()
        end_time = start_time + (duration_minutes * 60)

        while time.time() < end_time:
            metrics = self.collect_component_metrics(component_id)
            baseline_metrics.append(metrics)
            time.sleep(self.collection_interval)

        # Calculate baseline statistics
        if baseline_metrics:
            baseline = {
                "cpu_usage": statistics.mean(m.cpu_usage for m in baseline_metrics),
                "memory_usage": statistics.mean(
                    m.memory_usage for m in baseline_metrics
                ),
                "network_latency": statistics.mean(
                    m.network_latency for m in baseline_metrics
                ),
                "throughput": statistics.mean(m.throughput for m in baseline_metrics),
                "error_rate": statistics.mean(m.error_rate for m in baseline_metrics),
                "cache_hit_rate": statistics.mean(
                    m.cache_hit_rate for m in baseline_metrics
                ),
                "established_at": datetime.now(timezone.utc).isoformat(),
                "sample_count": len(baseline_metrics),
            }

            self.baselines[component_id] = baseline
            self._save_baselines()

            print(f"Baseline established for {component_id}: {baseline}")
            return baseline

        return None

    def set_performance_thresholds(
        self, component_id: str, thresholds: Dict[str, float]
    ):
        """Set performance thresholds for alerting."""
        self.thresholds[component_id] = {
            **thresholds,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save_thresholds()

    def check_thresholds(self, metrics: PerformanceMetrics) -> List[Dict[str, Any]]:
        """Check if metrics exceed configured thresholds."""
        alerts = []
        component_thresholds = self.thresholds.get(metrics.component_id, {})

        threshold_checks = [
            ("cpu_usage", metrics.cpu_usage),
            ("memory_usage", metrics.memory_usage),
            ("network_latency", metrics.network_latency),
            ("error_rate", metrics.error_rate),
        ]

        for metric_name, value in threshold_checks:
            threshold = component_thresholds.get(metric_name)
            if threshold and value > threshold:
                alerts.append(
                    {
                        "component_id": metrics.component_id,
                        "metric": metric_name,
                        "value": value,
                        "threshold": threshold,
                        "timestamp": metrics.timestamp.isoformat(),
                        "severity": (
                            "warning" if value < threshold * 1.5 else "critical"
                        ),
                    }
                )

        return alerts

    def get_performance_trends(
        self, component_id: str, hours: int = 24
    ) -> Dict[str, Any]:
        """Get performance trends for a component over the specified time period."""
        cutoff_time = datetime.now(timezone.utc).timestamp() - (hours * 3600)

        recent_metrics = [
            m
            for m in self.metrics_history[component_id]
            if m.timestamp.timestamp() > cutoff_time
        ]

        if not recent_metrics:
            return {"error": "No recent metrics available"}

        # Calculate trends
        trends = {
            "period_hours": hours,
            "sample_count": len(recent_metrics),
            "latest_metrics": asdict(recent_metrics[-1]) if recent_metrics else None,
            "averages": {
                "cpu_usage": statistics.mean(m.cpu_usage for m in recent_metrics),
                "memory_usage": statistics.mean(m.memory_usage for m in recent_metrics),
                "network_latency": statistics.mean(
                    m.network_latency for m in recent_metrics
                ),
                "throughput": statistics.mean(m.throughput for m in recent_metrics),
                "error_rate": statistics.mean(m.error_rate for m in recent_metrics),
                "cache_hit_rate": statistics.mean(
                    m.cache_hit_rate for m in recent_metrics
                ),
            },
        }

        # Add baseline comparison if available
        baseline = self.baselines.get(component_id)
        if baseline:
            trends["baseline_comparison"] = {
                "cpu_usage_change": trends["averages"]["cpu_usage"]
                - baseline["cpu_usage"],
                "memory_usage_change": trends["averages"]["memory_usage"]
                - baseline["memory_usage"],
                "latency_change": trends["averages"]["network_latency"]
                - baseline["network_latency"],
                "throughput_change": trends["averages"]["throughput"]
                - baseline["throughput"],
            }

        return trends

    def start_monitoring(self):
        """Start continuous monitoring in background thread."""
        if self.is_monitoring:
            return

        self.is_monitoring = True
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop, daemon=True
        )
        self.monitor_thread.start()
        print("Performance monitoring started")

    def stop_monitoring(self):
        """Stop continuous monitoring."""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5.0)
        print("Performance monitoring stopped")

    def _monitoring_loop(self):
        """Background monitoring loop."""
        while self.is_monitoring:
            try:
                for component_id in self.components.keys():
                    metrics = self.collect_component_metrics(component_id)

                    # Check for threshold violations
                    alerts = self.check_thresholds(metrics)
                    if alerts:
                        self._handle_alerts(alerts)

                time.sleep(self.collection_interval)
            except Exception as e:
                print(f"Error in monitoring loop: {e}")
                time.sleep(1.0)

    def _handle_alerts(self, alerts: List[Dict[str, Any]]):
        """Handle performance alerts."""
        # For now, just log alerts. In full implementation, this would
        # integrate with the alert manager from the design.
        for alert in alerts:
            print(f"PERFORMANCE ALERT: {alert}")

    def _load_baselines(self):
        """Load baseline data from storage."""
        baseline_file = self.storage_path / "baselines.json"
        if baseline_file.exists():
            try:
                with open(baseline_file, "r") as f:
                    self.baselines = json.load(f)
            except Exception as e:
                print(f"Error loading baselines: {e}")

    def _save_baselines(self):
        """Save baseline data to storage."""
        baseline_file = self.storage_path / "baselines.json"
        try:
            with open(baseline_file, "w") as f:
                json.dump(self.baselines, f, indent=2)
        except Exception as e:
            print(f"Error saving baselines: {e}")

    def _load_thresholds(self):
        """Load threshold data from storage."""
        threshold_file = self.storage_path / "thresholds.json"
        if threshold_file.exists():
            try:
                with open(threshold_file, "r") as f:
                    self.thresholds = json.load(f)
            except Exception as e:
                print(f"Error loading thresholds: {e}")

    def _save_thresholds(self):
        """Save threshold data to storage."""
        threshold_file = self.storage_path / "thresholds.json"
        try:
            with open(threshold_file, "w") as f:
                json.dump(self.thresholds, f, indent=2)
        except Exception as e:
            print(f"Error saving thresholds: {e}")

    def get_latest_metrics(self, component_id: str) -> Optional[PerformanceMetrics]:
        """Get the latest metrics for a component."""
        metrics_history = self.metrics_history.get(component_id)
        if metrics_history and len(metrics_history) > 0:
            return metrics_history[-1]
        return None

    def get_metrics_history(
        self, component_id: str, hours: int = 1
    ) -> List[PerformanceMetrics]:
        """Get metrics history for a component within the specified time window."""
        cutoff_time = datetime.now(timezone.utc).timestamp() - (hours * 3600)

        metrics_history = self.metrics_history.get(component_id, [])
        return [m for m in metrics_history if m.timestamp.timestamp() > cutoff_time]

    def export_metrics(self, component_id: str = None, format: str = "json") -> str:
        """Export metrics data for analysis."""
        if component_id:
            data = {
                "component_id": component_id,
                "metrics": [asdict(m) for m in self.metrics_history[component_id]],
                "baseline": self.baselines.get(component_id),
                "thresholds": self.thresholds.get(component_id),
            }
        else:
            data = {
                "all_components": {
                    comp_id: [asdict(m) for m in metrics]
                    for comp_id, metrics in self.metrics_history.items()
                },
                "baselines": self.baselines,
                "thresholds": self.thresholds,
            }

        if format == "json":
            return json.dumps(data, indent=2, default=str)
        else:
            return str(data)


# Global performance monitor instance
performance_monitor = PerformanceMonitor()
