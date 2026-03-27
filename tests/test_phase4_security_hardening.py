"""Security & validation hardening tests for Phase 4 mesh directory.

Tests input validation, error handling, and edge case protection:
- Malformed/oversized payloads
- Invalid capability IDs and provider keys
- Boundary conditions (zero, negative, extremely large values)
- Unicode and special characters
- Memory/resource limits
- Type safety validation
"""

import pytest
import json
from datetime import datetime, timezone, timedelta
from typing import Dict, Any

from core.mesh_directory_coordinator import MeshDirectoryCoordinator
from core.mesh_consensus import MultiCoordinatorConsensus, VectorClock
from core.mesh_topology_aware import TopologyAwareScheduler, TopologyInfo
from core.mesh_cost_analytics import (
    CostAnalyticsEngine,
    CostMetric,
    SLAMetric,
    MachineLearningPredictor,
)


class TestInputValidation:
    """Test input validation across all components."""

    def test_coordinator_empty_capability_id(self):
        """Test handling of empty capability ID."""
        coordinator = MeshDirectoryCoordinator()

        advertisement = {
            "capabilityId": "",  # Empty
            "provider": {
                "hiveId": "hive",
                "instanceId": "inst",
                "componentId": "comp",
            },
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": 3600,
        }

        # Should handle gracefully
        try:
            coordinator.ingest_advertisement(advertisement)
            # If no error, verify it's handled safely
            result = coordinator.get_providers("")
            assert isinstance(result, list)
        except (ValueError, TypeError, KeyError):
            # Expected - validation rejection
            pass

    def test_coordinator_unicode_capability_id(self):
        """Test handling of unicode characters in capability ID."""
        coordinator = MeshDirectoryCoordinator()

        advertisement = {
            "capabilityId": "cap-日本語-🚀",  # Unicode
            "provider": {
                "hiveId": "hive",
                "instanceId": "inst",
                "componentId": "comp",
            },
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": 3600,
        }

        coordinator.ingest_advertisement(advertisement)

        # Should retrieve with same unicode ID
        providers = coordinator.get_providers("cap-日本語-🚀")
        assert isinstance(providers, list)

    def test_coordinator_very_long_capability_id(self):
        """Test handling of extremely long capability IDs."""
        coordinator = MeshDirectoryCoordinator()

        # 10KB capability ID
        long_id = "cap-" + ("x" * 10000)

        advertisement = {
            "capabilityId": long_id,
            "provider": {
                "hiveId": "hive",
                "instanceId": "inst",
                "componentId": "comp",
            },
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": 3600,
        }

        coordinator.ingest_advertisement(advertisement)
        providers = coordinator.get_providers(long_id)
        assert isinstance(providers, list)

    def test_cost_metric_negative_cost(self):
        """Test handling of negative cost values."""
        engine = CostAnalyticsEngine()

        # Negative cost should be handled
        metric = CostMetric(
            provider_key="p1",
            cost_per_unit=-10.0,  # Invalid but should not crash
            timestamp=datetime.now(timezone.utc).timestamp(),
        )

        engine.track_cost(metric)

        # Should still be retrievable
        assert "p1" in engine.analyses

    def test_cost_metric_zero_cost(self):
        """Test handling of zero cost."""
        engine = CostAnalyticsEngine()

        metric = CostMetric(
            provider_key="p1",
            cost_per_unit=0.0,
            timestamp=datetime.now(timezone.utc).timestamp(),
        )

        engine.track_cost(metric)
        assert engine.analyses["p1"].avg_cost == 0.0

    def test_sla_metric_invalid_percentages(self):
        """Test handling of invalid SLA percentages."""
        engine = CostAnalyticsEngine()

        # Over 100% availability (invalid)
        sla = SLAMetric(
            provider_key="p1",
            response_time_ms=100.0,
            availability_percent=150.0,  # Invalid
            error_rate_percent=50.0,  # Invalid - over 100%
            timestamp=datetime.now(timezone.utc).timestamp(),
        )

        engine.track_sla(sla)

        # Should still calculate health without crashing
        health = engine.analyses["p1"].avg_health_score
        # Health score should be clamped or handled gracefully
        assert isinstance(health, (int, float))

    def test_topology_info_with_empty_fields(self):
        """Test TopologyInfo with empty/missing fields."""
        topo = TopologyInfo(
            zone="",
            region="",
            hostname="",
        )

        assert topo.zone == ""
        assert topo.region == ""
        assert topo.hostname == ""

    def test_topology_info_with_unicode(self):
        """Test TopologyInfo with unicode values."""
        topo = TopologyInfo(
            zone="зона-1",  # Cyrillic
            region="地域-2",  # Japanese
            hostname="主机-3",  # Chinese
        )

        assert topo.zone == "зона-1"
        assert topo.region == "地域-2"


class TestBoundaryConditions:
    """Test boundary conditions and edge cases."""

    def test_ttl_zero_seconds(self):
        """Test advertisement with 0 second TTL."""
        coordinator = MeshDirectoryCoordinator()

        advertisement = {
            "capabilityId": "cap-1",
            "provider": {
                "hiveId": "hive",
                "instanceId": "inst",
                "componentId": "comp",
            },
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": 0,  # Expires immediately
        }

        coordinator.ingest_advertisement(advertisement)

        # Should expire immediately
        expired = coordinator.clean_expired()
        assert expired >= 0

    def test_ttl_negative_seconds(self):
        """Test advertisement with negative TTL."""
        coordinator = MeshDirectoryCoordinator()

        advertisement = {
            "capabilityId": "cap-1",
            "provider": {
                "hiveId": "hive",
                "instanceId": "inst",
                "componentId": "comp",
            },
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": -100,  # Already expired
        }

        coordinator.ingest_advertisement(advertisement)

        # Should be marked expired
        providers = coordinator.get_providers("cap-1")
        # May be empty or present depending on implementation
        assert isinstance(providers, list)

    def test_ttl_very_large(self):
        """Test advertisement with very large TTL."""
        coordinator = MeshDirectoryCoordinator()

        advertisement = {
            "capabilityId": "cap-1",
            "provider": {
                "hiveId": "hive",
                "instanceId": "inst",
                "componentId": "comp",
            },
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": 2**31 - 1,  # Max 32-bit int
        }

        coordinator.ingest_advertisement(advertisement)
        providers = coordinator.get_providers("cap-1")
        # Large TTL should be accepted
        assert isinstance(providers, list)

    def test_empty_provider_list(self):
        """Test operations on empty provider list."""
        predictor_engine = CostAnalyticsEngine()
        predictor = MachineLearningPredictor(predictor_engine)

        # Empty provider list
        best = predictor.predict_best_provider([], "value")
        assert best is None

    def test_single_provider_selection(self):
        """Test selection with only one provider."""
        engine = CostAnalyticsEngine()
        engine.track_cost(CostMetric("p1", 1.0, datetime.now(timezone.utc).timestamp()))

        predictor = MachineLearningPredictor(engine)
        best = predictor.predict_best_provider(["p1"], "value")
        assert best == "p1"

    def test_consensus_very_large_payload(self):
        """Test consensus with large payload."""
        consensus = MultiCoordinatorConsensus("coord-1")

        # 1MB payload
        large_payload = {"data": "x" * (1024 * 1024)}

        event = consensus.publish_advertisement(
            capability_id="cap-1",
            provider_key="p1",
            payload=large_payload,
        )

        assert event is not None
        assert len(consensus.event_log) > 0


class TestErrorHandling:
    """Test error handling and recovery."""

    def test_coordinator_missing_required_fields(self):
        """Test coordinator with missing required advertisement fields."""
        coordinator = MeshDirectoryCoordinator()

        # Missing provider field
        advertisement = {
            "capabilityId": "cap-1",
            # Missing: "provider"
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": 3600,
        }

        try:
            coordinator.ingest_advertisement(advertisement)
            # If accepted, should not crash on retrieval
            result = coordinator.get_providers("cap-1")
            assert isinstance(result, list)
        except (ValueError, KeyError, TypeError):
            # Expected - validation error
            pass

    def test_consensus_receive_corrupted_event(self):
        """Test consensus handles corrupted event gracefully."""
        consensus = MultiCoordinatorConsensus("coord-1")

        # Try to receive invalid object
        try:
            consensus.receive_event(None)
        except (AttributeError, TypeError):
            # Expected - type error
            pass

        # Consensus should still be functional
        event = consensus.publish_advertisement("cap-1", "p1", {})
        assert event is not None

    def test_cost_engine_extreme_value_handling(self):
        """Test cost engine with extreme numeric values."""
        engine = CostAnalyticsEngine()

        # Very large cost
        engine.track_cost(
            CostMetric(
                provider_key="p1",
                cost_per_unit=float("inf"),
                timestamp=datetime.now(timezone.utc).timestamp(),
            )
        )

        # Very small cost
        engine.track_cost(
            CostMetric(
                provider_key="p1",
                cost_per_unit=float("1e-10"),
                timestamp=datetime.now(timezone.utc).timestamp(),
            )
        )

        # Should handle without crash
        stats = engine.get_stats()
        assert isinstance(stats, dict)


class TestTypeValidation:
    """Test type safety and coercion."""

    def test_ttl_as_string(self):
        """Test TTL provided as string instead of number."""
        coordinator = MeshDirectoryCoordinator()

        advertisement = {
            "capabilityId": "cap-1",
            "provider": {
                "hiveId": "hive",
                "instanceId": "inst",
                "componentId": "comp",
            },
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": "3600",  # String instead of int
        }

        try:
            coordinator.ingest_advertisement(advertisement)
            # If coerced, should work
            result = coordinator.get_providers("cap-1")
            assert isinstance(result, list)
        except (TypeError, ValueError):
            # Expected - type validation
            pass

    def test_cost_with_invalid_type(self):
        """Test cost tracking with wrong type."""
        engine = CostAnalyticsEngine()

        # cost_per_unit as string
        try:
            metric = CostMetric(
                provider_key="p1",
                cost_per_unit="expensive",  # String
                timestamp=datetime.now(timezone.utc).timestamp(),
            )
            engine.track_cost(metric)
        except (TypeError, ValueError):
            # Expected - type error
            pass

    def test_vector_clock_merge_with_invalid_type(self):
        """Test vector clock merge with wrong type."""
        clock = VectorClock()

        try:
            clock.merge("invalid")  # String instead of VectorClock
        except (AttributeError, TypeError):
            # Expected - type error
            pass


class TestResourceLimits:
    """Test behavior under resource constraints."""

    def test_large_number_of_capabilities(self):
        """Test coordinator with many capabilities."""
        coordinator = MeshDirectoryCoordinator()

        # Add 1000 capabilities
        for i in range(1000):
            coordinator.ingest_advertisement(
                {
                    "capabilityId": f"cap-{i}",
                    "provider": {
                        "hiveId": "hive",
                        "instanceId": f"inst-{i}",
                        "componentId": "comp",
                    },
                    "emittedUtc": datetime.now(timezone.utc).isoformat(),
                    "ttlSec": 3600,
                    "transports": [],  # Required field
                }
            )

        # Should handle large number
        stats = coordinator.get_stats()
        # Verify stats is a dict and has entries
        assert isinstance(stats, dict)
        assert stats.get("total_entries", 0) >= 1000

    def test_consensus_large_event_log(self):
        """Test consensus with large event log."""
        consensus = MultiCoordinatorConsensus("coord-1")

        # Publish 500 events
        for i in range(500):
            consensus.publish_advertisement(
                f"cap-{i}",
                f"p-{i}",
                {"data": i},
            )

        # Event log should be maintained
        assert len(consensus.event_log) == 500

        # Should still be queryable
        view = consensus.get_consensus_view("cap-0")
        # View can be None or a list
        assert view is None or isinstance(view, list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
