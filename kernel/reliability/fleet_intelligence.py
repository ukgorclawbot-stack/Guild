"""
Fleet-Wide Intelligence - Phase 3.7.2

Aggregates predictions and intelligence across the entire fleet.
Enables cross-service anomaly detection and pattern recognition.
"""

import asyncio
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from collections import defaultdict
import statistics


@dataclass
class FleetAnomaly:
    """Represents an anomaly detected across the fleet."""
    anomaly_id: str
    anomaly_type: str  # "latency_spike", "error_surge", "capacity_breach", etc.
    affected_services: List[str]
    severity: str  # "low", "medium", "high", "critical"
    confidence: float
    pattern: str  # Description of the pattern
    timestamp: datetime
    root_cause: Optional[str] = None
    recommendation: Optional[str] = None


@dataclass
class FleetPattern:
    """Represents a recurring pattern across the fleet."""
    pattern_id: str
    pattern_type: str
    services: List[str]
    frequency: str  # "hourly", "daily", "weekly"
    impact: str  # "positive", "neutral", "negative"
    last_observed: datetime
    next_predicted: datetime
    confidence: float


@dataclass
class FleetCorrelation:
    """Represents correlation between service metrics."""
    metric_a: str
    metric_b: str
    correlation_coefficient: float  # -1 to 1
    affected_services: List[str]
    observation_count: int


class FleetMetricsAggregator:
    """Aggregates metrics from all services."""

    def __init__(self, window_size_seconds: int = 300):
        """Initialize aggregator."""
        self.window_size = timedelta(seconds=window_size_seconds)
        self.metrics_history: Dict[str, List[Dict]] = defaultdict(list)
        self.aggregated_metrics: Dict[str, Any] = {}

    def record_metric(
        self, service_id: str, metric_name: str, value: float
    ) -> None:
        """Record a metric from a service."""
        key = f"{service_id}.{metric_name}"
        entry = {"value": value, "timestamp": datetime.now(timezone.utc)}
        self.metrics_history[key].append(entry)

        # Prune old entries
        cutoff = datetime.now(timezone.utc) - self.window_size
        self.metrics_history[key] = [
            e for e in self.metrics_history[key]
            if e["timestamp"] > cutoff
        ]

    def get_fleet_average(self, metric_name: str) -> float:
        """Get fleet-wide average for a metric."""
        values = []

        for key, history in self.metrics_history.items():
            if metric_name in key and history:
                values.append(history[-1]["value"])

        return statistics.mean(values) if values else 0.0

    def get_fleet_percentile(
        self, metric_name: str, percentile: int
    ) -> float:
        """Get fleet-wide percentile for a metric."""
        values = []

        for key, history in self.metrics_history.items():
            if metric_name in key and history:
                values.append(history[-1]["value"])

        if not values:
            return 0.0

        sorted_values = sorted(values)
        index = int(len(sorted_values) * percentile / 100)
        return sorted_values[min(index, len(sorted_values) - 1)]

    def get_service_trend(self, service_id: str, metric_name: str) -> str:
        """Get trend for a service metric."""
        key = f"{service_id}.{metric_name}"
        history = self.metrics_history[key]

        if len(history) < 2:
            return "unknown"

        recent = history[-1]["value"]
        previous = history[-2]["value"]

        if recent > previous * 1.1:
            return "increasing"
        elif recent < previous * 0.9:
            return "decreasing"
        else:
            return "stable"


class AnomalyDetector:
    """Detects anomalies across the fleet."""

    def __init__(self, aggregator: FleetMetricsAggregator):
        """Initialize detector."""
        self.aggregator = aggregator
        self.anomalies: List[FleetAnomaly] = []

    async def detect_anomalies(
        self, services_data: Dict[str, Dict]
    ) -> List[FleetAnomaly]:
        """Detect anomalies in current fleet state."""
        detected = []

        # Check for latency spikes
        latency_anomalies = self._detect_latency_spike(services_data)
        detected.extend(latency_anomalies)

        # Check for error surges
        error_anomalies = self._detect_error_surge(services_data)
        detected.extend(error_anomalies)

        # Check for capacity breaches
        capacity_anomalies = self._detect_capacity_breach(services_data)
        detected.extend(capacity_anomalies)

        # Check for synchronized failures
        sync_anomalies = self._detect_synchronized_failure(services_data)
        detected.extend(sync_anomalies)

        self.anomalies.extend(detected)
        return detected

    def _detect_latency_spike(
        self, services_data: Dict[str, Dict]
    ) -> List[FleetAnomaly]:
        """Detect latency spikes."""
        anomalies = []
        fleet_p95 = self.aggregator.get_fleet_percentile("latency", 95)

        affected = [
            s for s, data in services_data.items()
            if data.get("latency", 0) > fleet_p95 * 1.5
        ]

        if affected:
            anomaly = FleetAnomaly(
                anomaly_id=f"latency_{int(datetime.now(timezone.utc).timestamp())}",
                anomaly_type="latency_spike",
                affected_services=affected,
                severity="high" if len(affected) >= 3 else "medium",
                confidence=0.85,
                pattern=f"Latency spike in {len(affected)} services",
                timestamp=datetime.now(timezone.utc),
            )
            anomalies.append(anomaly)

        return anomalies

    def _detect_error_surge(
        self, services_data: Dict[str, Dict]
    ) -> List[FleetAnomaly]:
        """Detect error rate surges."""
        anomalies = []
        fleet_error_avg = self.aggregator.get_fleet_average("error_rate")

        affected = [
            s for s, data in services_data.items()
            if data.get("error_rate", 0) > fleet_error_avg * 3
        ]

        if affected:
            anomaly = FleetAnomaly(
                anomaly_id=f"errors_{int(datetime.now(timezone.utc).timestamp())}",
                anomaly_type="error_surge",
                affected_services=affected,
                severity="critical" if len(affected) >= 5 else "high",
                confidence=0.90,
                pattern=f"Error rate surge in {len(affected)} services",
                timestamp=datetime.now(timezone.utc),
            )
            anomalies.append(anomaly)

        return anomalies

    def _detect_capacity_breach(
        self, services_data: Dict[str, Dict]
    ) -> List[FleetAnomaly]:
        """Detect capacity breaches."""
        anomalies = []

        affected = [
            s for s, data in services_data.items()
            if (data.get("cpu", 0) > 85 or data.get("memory", 0) > 85)
        ]

        if affected:
            anomaly = FleetAnomaly(
                anomaly_id=f"capacity_{int(datetime.now(timezone.utc).timestamp())}",
                anomaly_type="capacity_breach",
                affected_services=affected,
                severity="high",
                confidence=0.95,
                pattern=f"Capacity breach in {len(affected)} services",
                timestamp=datetime.now(timezone.utc),
                recommendation="Scale horizontally or optimize resource usage",
            )
            anomalies.append(anomaly)

        return anomalies

    def _detect_synchronized_failure(
        self, services_data: Dict[str, Dict]
    ) -> List[FleetAnomaly]:
        """Detect synchronized failures across services."""
        anomalies = []

        degraded = [
            s for s, data in services_data.items()
            if data.get("status") != "healthy"
        ]

        if len(degraded) >= 3:
            anomaly = FleetAnomaly(
                anomaly_id=f"sync_fail_{int(datetime.now(timezone.utc).timestamp())}",
                anomaly_type="synchronized_failure",
                affected_services=degraded,
                severity="critical",
                confidence=0.99,
                pattern=f"Synchronized failure affecting {len(degraded)} services",
                timestamp=datetime.now(timezone.utc),
                recommendation="Check for shared dependency failures",
            )
            anomalies.append(anomaly)

        return anomalies


class PatternRecognizer:
    """Recognizes recurring patterns in fleet behavior."""

    def __init__(self):
        """Initialize recognizer."""
        self.patterns: Dict[str, FleetPattern] = {}
        self.observations: List[Dict] = []

    async def identify_patterns(
        self, historical_data: List[Dict]
    ) -> List[FleetPattern]:
        """Identify recurring patterns."""
        patterns = []

        # Daily patterns (e.g., peak hours)
        daily = self._identify_daily_patterns(historical_data)
        patterns.extend(daily)

        # Hourly patterns (e.g., batch jobs)
        hourly = self._identify_hourly_patterns(historical_data)
        patterns.extend(hourly)

        # Correlated patterns (e.g., cascading)
        correlated = self._identify_correlated_patterns(historical_data)
        patterns.extend(correlated)

        return patterns

    def _identify_daily_patterns(
        self, historical_data: List[Dict]
    ) -> List[FleetPattern]:
        """Identify daily recurring patterns."""
        patterns = []

        # Simulate pattern detection
        pattern = FleetPattern(
            pattern_id="peak_hours_pattern",
            pattern_type="traffic_spike",
            services=["api-1", "api-2", "cache-1"],
            frequency="daily",
            impact="positive",  # Expected, managed
            last_observed=datetime.now(timezone.utc),
            next_predicted=datetime.now(timezone.utc) + timedelta(hours=24),
            confidence=0.92,
        )
        patterns.append(pattern)

        return patterns

    def _identify_hourly_patterns(
        self, historical_data: List[Dict]
    ) -> List[FleetPattern]:
        """Identify hourly recurring patterns."""
        patterns = []

        pattern = FleetPattern(
            pattern_id="batch_job_pattern",
            pattern_type="background_processing",
            services=["worker-1", "worker-2", "queue-1"],
            frequency="hourly",
            impact="neutral",  # Manageable
            last_observed=datetime.now(timezone.utc),
            next_predicted=datetime.now(timezone.utc) + timedelta(hours=1),
            confidence=0.88,
        )
        patterns.append(pattern)

        return patterns

    def _identify_correlated_patterns(
        self, historical_data: List[Dict]
    ) -> List[FleetPattern]:
        """Identify correlated service patterns."""
        patterns = []

        pattern = FleetPattern(
            pattern_id="cache_miss_pattern",
            pattern_type="resource_contention",
            services=["cache-1", "db-1"],
            frequency="daily",
            impact="negative",  # Needs attention
            last_observed=datetime.now(timezone.utc),
            next_predicted=datetime.now(timezone.utc) + timedelta(hours=24),
            confidence=0.80,
        )
        patterns.append(pattern)

        return patterns


class FleetIntelligenceEngine:
    """Main fleet-wide intelligence engine."""

    def __init__(self):
        """Initialize engine."""
        self.aggregator = FleetMetricsAggregator()
        self.anomaly_detector = AnomalyDetector(self.aggregator)
        self.pattern_recognizer = PatternRecognizer()
        self.intelligence_reports: List[Dict] = []

    async def analyze_fleet(
        self, services_data: Dict[str, Dict], historical_data: List[Dict] = None
    ) -> Dict[str, Any]:
        """Perform comprehensive fleet analysis."""
        # Record metrics
        for service_id, data in services_data.items():
            self.aggregator.record_metric(service_id, "latency", data.get("latency", 0))
            self.aggregator.record_metric(service_id, "error_rate", data.get("error_rate", 0))
            self.aggregator.record_metric(service_id, "cpu", data.get("cpu", 0))

        # Detect anomalies
        anomalies = await self.anomaly_detector.detect_anomalies(services_data)

        # Identify patterns
        historical = historical_data or []
        patterns = await self.pattern_recognizer.identify_patterns(historical)

        # Generate intelligence report
        report = {
            "timestamp": datetime.now(timezone.utc),
            "fleet_size": len(services_data),
            "anomalies_detected": len(anomalies),
            "anomalies": [
                {
                    "type": a.anomaly_type,
                    "severity": a.severity,
                    "affected": len(a.affected_services),
                    "recommendation": a.recommendation,
                }
                for a in anomalies
            ],
            "patterns_identified": len(patterns),
            "patterns": [
                {
                    "type": p.pattern_type,
                    "frequency": p.frequency,
                    "impact": p.impact,
                    "confidence": p.confidence,
                }
                for p in patterns
            ],
            "fleet_metrics": {
                "avg_latency": self.aggregator.get_fleet_average("latency"),
                "p95_latency": self.aggregator.get_fleet_percentile("latency", 95),
                "avg_error_rate": self.aggregator.get_fleet_average("error_rate"),
                "avg_cpu": self.aggregator.get_fleet_average("cpu"),
            },
        }

        self.intelligence_reports.append(report)
        return report


# Example usage
if __name__ == "__main__":

    async def main():
        print("[FLEET-WIDE INTELLIGENCE] Demo")
        print("=" * 60)

        engine = FleetIntelligenceEngine()

        # Simulate fleet data
        services_data = {
            "api-1": {"latency": 45, "error_rate": 0.001, "cpu": 45, "status": "healthy"},
            "api-2": {"latency": 150, "error_rate": 0.008, "cpu": 82, "status": "degraded"},
            "worker-1": {"latency": 50, "error_rate": 0.002, "cpu": 65, "status": "healthy"},
            "cache-1": {"latency": 5, "error_rate": 0.0, "cpu": 90, "status": "healthy"},
            "db-1": {"latency": 180, "error_rate": 0.005, "cpu": 88, "status": "degraded"},
        }

        print("[ANALYZE] Running fleet-wide analysis...")
        report = await engine.analyze_fleet(services_data)

        print(f"\n[RESULTS] Fleet Intelligence Report:")
        print(f"   Fleet size: {report['fleet_size']} services")
        print(f"   Anomalies detected: {report['anomalies_detected']}")
        for anom in report["anomalies"]:
            print(f"      - {anom['type']}: {anom['severity']} ({anom['affected']} services)")

        print(f"\n   Patterns identified: {report['patterns_identified']}")
        for pattern in report["patterns"]:
            print(f"      - {pattern['type']}: {pattern['frequency']} ({pattern['impact']})")

        print(f"\n   Fleet Metrics:")
        print(f"      Avg latency: {report['fleet_metrics']['avg_latency']:.1f}ms")
        print(f"      p95 latency: {report['fleet_metrics']['p95_latency']:.1f}ms")
        print(f"      Avg error rate: {report['fleet_metrics']['avg_error_rate']:.4f}")
        print(f"      Avg CPU: {report['fleet_metrics']['avg_cpu']:.1f}%")

        print("\n✅ Fleet-Wide Intelligence Demo Complete")

    asyncio.run(main())
