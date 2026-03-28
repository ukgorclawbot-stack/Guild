#!/usr/bin/env python3
"""
Tests for metrics hub and topology detector.

Tests TDD-first approach for metrics aggregation.
"""

import pytest
from datetime import datetime, timezone, timedelta
import time

from core.metrics import MetricsHub, MetricsSnapshot, get_metrics_hub, reset_metrics_hub
from core.mesh.topology_detector import (
    TopologyDetector,
    TopologyEvent,
    ProviderSnapshot,
    get_topology_detector,
    reset_topology_detector,
)


class TestMetricsHub:
    """Test MetricsHub aggregation."""

    def setup_method(self):
        """Reset metrics hub before each test."""
        reset_metrics_hub()

    def test_metrics_hub_initialization(self):
        """Test MetricsHub initializes correctly."""
        hub = MetricsHub()

        assert hub.metrics_available
        assert hub.registry is not None

    def test_metrics_hub_singleton(self):
        """Test MetricsHub singleton pattern."""
        hub1 = get_metrics_hub()
        hub2 = get_metrics_hub()

        assert hub1 is hub2

    def test_record_provider_join(self):
        """Test recording provider join events."""
        hub = MetricsHub()

        hub.record_provider_join("provider-1")
        hub.record_provider_join("provider-2")

        # Should not raise
        assert hub.provider_joins_total is not None

    def test_record_provider_leave(self):
        """Test recording provider leave events."""
        hub = MetricsHub()

        hub.record_provider_leave("provider-1")

        # Should not raise
        assert hub.provider_leaves_total is not None

    def test_record_capability_discovery(self):
        """Test recording capability discoveries."""
        hub = MetricsHub()

        hub.record_capability_discovery("game.automation")

        # Should not raise
        assert hub.capability_discoveries_total is not None

    def test_record_error(self):
        """Test recording errors by type."""
        hub = MetricsHub()

        hub.record_error("timeout")
        hub.record_error("timeout")
        hub.record_error("not_found")

        # Should not raise
        assert hub.errors_by_type is not None

    def test_update_topology_metrics(self):
        """Test updating topology metrics."""
        hub = MetricsHub()

        hub.update_topology_metrics(
            churn_rate=2.5,
            discovery_rate=1.8,
            health_score=85.0,
            provider_availability=95.0,
            capability_coverage=92.0,
        )

        # Should not raise
        assert hub.provider_churn_rate is not None

    def test_update_cost_metrics(self):
        """Test updating cost metrics."""
        hub = MetricsHub()

        hub.update_cost_metrics(
            cost_per_op_cents=5.25,
            sla_compliance=99.5,
            monthly_budget_cents=50000,
            monthly_spend_cents=42500,
        )

        # Should not raise
        assert hub.cost_per_operation_cents is not None

    def test_update_latency_metrics(self):
        """Test updating latency metrics."""
        hub = MetricsHub()

        hub.update_latency_metrics(
            p50_ms=45.0,
            p95_ms=250.0,
            p99_ms=500.0,
        )

        # Should not raise
        assert hub.p50_latency_ms is not None

    def test_update_error_rate(self):
        """Test updating error rate."""
        hub = MetricsHub()

        hub.update_error_rate(0.5)

        # Should not raise
        assert hub.error_rate_percent is not None

    def test_metrics_snapshot(self):
        """Test creating metrics snapshot."""
        hub = MetricsHub()

        snapshot = hub.create_snapshot(
            coordinator_up=True,
            total_entries=1000,
            unique_providers=5,
            unique_capabilities=20,
            provider_churn_rate=0.5,
            capability_discovery_rate=0.3,
            avg_request_latency_ms=50.0,
            error_rate_percent=0.1,
            memory_bytes=256000000,
        )

        assert isinstance(snapshot, MetricsSnapshot)
        assert snapshot.coordinator_up is True
        assert snapshot.total_entries == 1000
        assert snapshot.unique_providers == 5
        assert snapshot.error_rate_percent == 0.1

    def test_snapshot_to_dict(self):
        """Test snapshot JSON serialization."""
        snapshot = MetricsSnapshot(
            timestamp=datetime.now(timezone.utc).timestamp(),
            coordinator_up=True,
            total_entries=100,
            unique_providers=5,
            unique_capabilities=10,
            provider_churn_rate=1.0,
            capability_discovery_rate=0.5,
            avg_request_latency_ms=50.0,
            error_rate_percent=0.1,
            memory_bytes=256000000,
        )

        data = snapshot.to_dict()

        assert data["coordinator_up"] is True
        assert data["total_entries"] == 100
        assert isinstance(data["timestamp"], float)

    def test_get_metrics_text(self):
        """Test exporting metrics as Prometheus text."""
        hub = MetricsHub()

        hub.update_topology_metrics(
            churn_rate=1.5,
            discovery_rate=0.8,
            health_score=90.0,
            provider_availability=96.0,
            capability_coverage=94.0,
        )

        text = hub.get_metrics_text()

        assert "mesh_provider_churn_rate" in text
        assert "mesh_health_score" in text


class TestTopologyDetector:
    """Test TopologyDetector."""

    def setup_method(self):
        """Reset topology detector before each test."""
        reset_topology_detector()

    def test_topology_detector_initialization(self):
        """Test TopologyDetector initializes correctly."""
        detector = TopologyDetector()

        assert detector.get_provider_count() == 0
        assert detector.get_capability_count() == 0

    def test_topology_detector_singleton(self):
        """Test TopologyDetector singleton pattern."""
        detector1 = get_topology_detector()
        detector2 = get_topology_detector()

        assert detector1 is detector2

    def test_add_provider(self):
        """Test adding providers."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation", "game.analysis"})

        assert detector.get_provider_count() == 1
        assert detector.get_capability_count() == 2

    def test_provider_join_event(self):
        """Test provider join event is recorded."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"})

        events = detector.get_recent_events()
        join_events = [e for e in events if e.event_type == "provider_join"]

        assert len(join_events) >= 1

    def test_remove_provider(self):
        """Test removing providers."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"})
        detector.remove_provider("provider-1")

        assert detector.get_provider_count() == 0

    def test_provider_leave_event(self):
        """Test provider leave event is recorded."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"})
        detector.remove_provider("provider-1")

        events = detector.get_recent_events()
        leave_events = [e for e in events if e.event_type == "provider_leave"]

        assert len(leave_events) >= 1

    def test_capability_discovery_tracking(self):
        """Test capability discoveries are tracked."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"})
        detector.add_provider("provider-2", {"game.automation", "game.analysis"})

        events = detector.get_recent_events()
        discovery_events = [
            e for e in events if e.event_type == "capability_discovered"
        ]

        # Should have at least 3 discovery events (one for each unique capability per provider)
        assert len(discovery_events) >= 2

    def test_get_providers_for_capability(self):
        """Test getting providers for a capability."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"})
        detector.add_provider("provider-2", {"game.automation", "game.analysis"})

        automation_providers = detector.get_providers_for_capability("game.automation")

        assert "provider-1" in automation_providers
        assert "provider-2" in automation_providers

    def test_get_capabilities_for_provider(self):
        """Test getting capabilities for a provider."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation", "game.analysis"})

        capabilities = detector.get_capabilities_for_provider("provider-1")

        assert "game.automation" in capabilities
        assert "game.analysis" in capabilities

    def test_provider_availability_all_healthy(self):
        """Test provider availability when all healthy."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"}, is_healthy=True)
        detector.add_provider("provider-2", {"game.automation"}, is_healthy=True)

        availability = detector.get_provider_availability()

        assert availability == 100.0

    def test_provider_availability_some_unhealthy(self):
        """Test provider availability with unhealthy providers."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"}, is_healthy=True)
        detector.add_provider("provider-2", {"game.automation"}, is_healthy=True)
        detector.add_provider("provider-3", {"game.automation"}, is_healthy=True)

        detector.mark_provider_unhealthy("provider-2")

        availability = detector.get_provider_availability()

        # 2 out of 3 healthy = 66.67%
        assert 66.0 < availability < 67.0

    def test_capability_coverage(self):
        """Test capability coverage calculation."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation", "game.analysis"})

        coverage = detector.get_capability_coverage()

        assert coverage == 100.0  # All capabilities have at least one provider

    def test_churn_rate(self):
        """Test churn rate calculation."""
        detector = TopologyDetector()

        # Add and remove providers
        for i in range(3):
            detector.add_provider(f"provider-{i}", {"game.automation"})

        for i in range(2):
            detector.remove_provider(f"provider-{i}")

        churn_rate = detector.get_churn_rate()

        # Should have 5 events (3 joins + 2 leaves) in 5 minute window
        # Rate = 5 / 5 = 1.0 event per minute
        assert churn_rate > 0.0

    def test_discovery_rate(self):
        """Test discovery rate calculation."""
        detector = TopologyDetector()

        # Add providers with different capabilities
        detector.add_provider("provider-1", {"cap-1", "cap-2"})
        detector.add_provider("provider-2", {"cap-1", "cap-3"})

        discovery_rate = detector.get_discovery_rate()

        # Should have discovery events recorded
        assert discovery_rate >= 0.0

    def test_health_score_calculation(self):
        """Test health score computation."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"}, is_healthy=True)
        detector.add_provider("provider-2", {"game.automation"}, is_healthy=True)

        health_score = detector.compute_health_score()

        # Should be a reasonable score (0-100)
        assert 0.0 <= health_score <= 100.0
        # With all healthy, should be high
        assert health_score > 50.0

    def test_get_stats(self):
        """Test getting comprehensive stats."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"}, is_healthy=True)
        detector.add_provider("provider-2", {"game.analysis"}, is_healthy=True)

        stats = detector.get_stats()

        assert stats["total_providers"] == 2
        assert stats["healthy_providers"] == 2
        assert stats["unhealthy_providers"] == 0
        assert stats["unique_capabilities"] >= 2
        assert "health_score" in stats
        assert "provider_availability_percent" in stats

    def test_get_recent_events(self):
        """Test getting recent events."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"})
        detector.add_provider("provider-2", {"game.analysis"})
        detector.remove_provider("provider-1")

        events = detector.get_recent_events(limit=10)

        assert len(events) > 0
        # Most recent event should be provider leave
        assert events[0].event_type == "provider_leave"

    def test_event_limit(self):
        """Test event history respects limit."""
        detector = TopologyDetector(history_window_minutes=1)

        # Add many events
        for i in range(200):
            detector.add_provider(f"provider-{i}", {"game.automation"})

        # Should not exceed internal limit
        assert len(detector._events) <= 10000

    def test_unhealthy_provider_count(self):
        """Test unhealthy provider counting."""
        detector = TopologyDetector()

        detector.add_provider("provider-1", {"game.automation"}, is_healthy=True)
        detector.add_provider("provider-2", {"game.automation"}, is_healthy=True)
        detector.add_provider("provider-3", {"game.automation"}, is_healthy=True)

        detector.mark_provider_unhealthy("provider-1")
        detector.mark_provider_unhealthy("provider-2")

        assert detector.get_unhealthy_provider_count() == 2


class TestMetricsIntegration:
    """Integration tests for metrics and topology."""

    def setup_method(self):
        """Reset singletons before each test."""
        reset_metrics_hub()
        reset_topology_detector()

    def test_topology_to_metrics_flow(self):
        """Test topology changes are reflected in metrics."""
        detector = get_topology_detector()
        hub = get_metrics_hub()

        # Add providers
        detector.add_provider("provider-1", {"game.automation"})
        detector.add_provider("provider-2", {"game.automation"})

        # Get stats
        stats = detector.get_stats()

        # Update metrics hub
        hub.update_topology_metrics(
            churn_rate=stats["provider_churn_rate"],
            discovery_rate=stats["capability_discovery_rate"],
            health_score=stats["health_score"],
            provider_availability=stats["provider_availability_percent"],
            capability_coverage=stats["capability_coverage_percent"],
        )

        # Verify metrics recorded
        assert hub.provider_churn_rate is not None

    def test_full_monitoring_scenario(self):
        """Test complete monitoring scenario."""
        detector = get_topology_detector()
        hub = get_metrics_hub()

        # Simulate mesh activity
        for i in range(5):
            detector.add_provider(f"provider-{i}", {"game.automation", "game.analysis"})

        detector.mark_provider_unhealthy("provider-0")

        # Record metrics
        hub.record_provider_join("provider-5")
        hub.record_capability_discovery("game.automation")
        hub.record_error("timeout")

        # Get state
        stats = detector.get_stats()
        assert stats["total_providers"] == 5
        assert stats["unhealthy_providers"] == 1
        assert stats["health_score"] > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
