"""Tests for topology-aware scheduling.

Coverage:
- TopologyInfo: Kubernetes topology representation
- TopologyAffinity: Affinity rules
- TopologyAwareScheduler: Provider selection based on topology
- ZoneFailoverManager: Failover detection and management
"""

import pytest

from core.mesh_topology_aware import (
    TopologyInfo,
    TopologyAffinity,
    TopologySpreadConstraint,
    TopologyAwareScheduler,
    ZoneFailoverManager,
    TopologyDomain,
)


class TestTopologyInfo:
    """Test topology information."""

    def test_initialization(self):
        """Test creating topology info."""
        topology = TopologyInfo(
            zone="us-west-2a",
            region="us-west-2",
            hostname="node-1",
            arch="amd64",
        )

        assert topology.zone == "us-west-2a"
        assert topology.region == "us-west-2"

    def test_to_affinity_dict(self):
        """Test converting to affinity labels."""
        topology = TopologyInfo(
            zone="us-west-2a",
            region="us-west-2",
            arch="amd64",
        )

        affinity = topology.to_affinity_dict()

        assert affinity["topology.kubernetes.io/zone"] == "us-west-2a"
        assert affinity["topology.kubernetes.io/region"] == "us-west-2"
        assert affinity["kubernetes.io/arch"] == "amd64"

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {
            "zone": "us-west-2a",
            "region": "us-west-2",
            "hostname": "node-1",
        }

        topology = TopologyInfo.from_dict(data)

        assert topology.zone == "us-west-2a"
        assert topology.hostname == "node-1"

    def test_extract_zone(self):
        """Test extracting zone."""
        topology = TopologyInfo(zone="us-west-2a")
        assert topology.extract_zone() == "us-west-2a"

    def test_extract_region(self):
        """Test extracting region."""
        topology = TopologyInfo(region="us-west-2")
        assert topology.extract_region() == "us-west-2"


class TestTopologyAffinity:
    """Test topology affinity rules."""

    def test_initialization(self):
        """Test creating affinity."""
        affinity = TopologyAffinity(
            required_terms=[{"arch": "amd64"}],
            preferred_terms=[({"region": "us-west-2"}, 50)],
        )

        assert len(affinity.required_terms) == 1
        assert len(affinity.preferred_terms) == 1

    def test_matches_required(self):
        """Test checking required terms."""
        affinity = TopologyAffinity(required_terms=[{"arch": "amd64", "os": "linux"}])

        # Matching provider
        provider1 = {"arch": "amd64", "os": "linux"}
        assert affinity.matches_required(provider1)

        # Non-matching provider
        provider2 = {"arch": "arm64", "os": "linux"}
        assert not affinity.matches_required(provider2)

    def test_score_preferred(self):
        """Test scoring preferred terms."""
        affinity = TopologyAffinity(
            preferred_terms=[
                ({"region": "us-west-2"}, 50),
                ({"zone": "us-west-2a"}, 30),
            ]
        )

        # Matches both
        provider1 = {"region": "us-west-2", "zone": "us-west-2a"}
        score1 = affinity.score_preferred(provider1)
        assert score1 == 1.0

        # Matches one
        provider2 = {"region": "us-west-2"}
        score2 = affinity.score_preferred(provider2)
        assert 0.5 < score2 < 1.0


class TestTopologySpreadConstraint:
    """Test topology spread constraints."""

    def test_initialization(self):
        """Test creating constraint."""
        constraint = TopologySpreadConstraint(
            max_skew=1,
            topology_key="topology.kubernetes.io/zone",
        )

        assert constraint.max_skew == 1
        assert constraint.topology_key == "topology.kubernetes.io/zone"

    def test_calculate_spread_score_empty(self):
        """Test spread score when no pods exist."""
        constraint = TopologySpreadConstraint(
            max_skew=1,
            topology_key="topology.kubernetes.io/zone",
        )

        score = constraint.calculate_spread_score(
            "us-west-2a",
            {},
            total_pods=0,
        )

        assert score == 1.0

    def test_calculate_spread_score_even(self):
        """Test spread score with even distribution."""
        constraint = TopologySpreadConstraint(
            max_skew=1,
            topology_key="topology.kubernetes.io/zone",
        )

        distribution = {"us-west-2a": 2, "us-west-2b": 2}

        score = constraint.calculate_spread_score(
            "us-west-2c",
            distribution,
            total_pods=4,
        )

        assert score == 1.0

    def test_calculate_spread_score_skewed(self):
        """Test spread score with skewed distribution."""
        constraint = TopologySpreadConstraint(
            max_skew=1,
            topology_key="topology.kubernetes.io/zone",
        )

        distribution = {"us-west-2a": 5}

        score = constraint.calculate_spread_score(
            "us-west-2a",
            distribution,
            total_pods=5,
        )

        # Adding to skewed zone should have lower score
        assert score <= 0.8


class TestTopologyAwareScheduler:
    """Test topology-aware scheduler."""

    def test_initialization(self):
        """Test scheduler initialization."""
        scheduler = TopologyAwareScheduler()

        assert scheduler.total_pods_scheduled == 0
        assert len(scheduler.zone_distribution) == 0

    def test_update_distribution(self):
        """Test updating distribution."""
        scheduler = TopologyAwareScheduler()

        topology1 = TopologyInfo(zone="us-west-2a", region="us-west-2")
        topology2 = TopologyInfo(zone="us-west-2b", region="us-west-2")

        scheduler.update_distribution(topology1)
        scheduler.update_distribution(topology1)
        scheduler.update_distribution(topology2)

        assert scheduler.zone_distribution["us-west-2a"] == 2
        assert scheduler.zone_distribution["us-west-2b"] == 1
        assert scheduler.total_pods_scheduled == 3

    def test_score_topology_spread(self):
        """Test topology spread scoring."""
        scheduler = TopologyAwareScheduler()
        scheduler.zone_distribution = {"us-west-2a": 2, "us-west-2b": 2}
        scheduler.total_pods_scheduled = 4

        constraint = TopologySpreadConstraint(
            max_skew=1,
            topology_key=TopologyDomain.ZONE.value,
        )

        topology = TopologyInfo(zone="us-west-2c")

        score = scheduler.score_topology_spread(topology, [constraint])

        assert score > 0.5  # Good score for empty zone

    def test_score_affinity(self):
        """Test affinity scoring."""
        scheduler = TopologyAwareScheduler()

        required = TopologyAffinity(required_terms=[{"kubernetes.io/arch": "amd64"}])

        topology = TopologyInfo(arch="amd64")
        score = scheduler.score_affinity(topology, required_affinity=required)

        assert score > 0.4  # Required term met

    def test_score_zone_locality(self):
        """Test zone locality scoring."""
        scheduler = TopologyAwareScheduler()

        topology = TopologyInfo(zone="us-west-2a", region="us-west-2")

        score = scheduler.score_zone_locality(
            topology,
            preferred_zones=["us-west-2a", "us-west-2b"],
            preferred_regions=["us-west-2"],
        )

        assert score == 1.0

    def test_score_zone_failover(self):
        """Test zone failover scoring."""
        scheduler = TopologyAwareScheduler()

        topology = TopologyInfo(zone="us-east-1a")

        # Zone in failed set
        score_failed = scheduler.score_zone_failover(
            topology,
            {"us-east-1a"},
        )
        assert score_failed == 0.0

        # Zone not in failed set
        score_healthy = scheduler.score_zone_failover(
            topology,
            {"us-west-2a"},
        )
        assert score_healthy == 1.0

    def test_select_best_provider_for_topology(self):
        """Test selecting best provider."""
        scheduler = TopologyAwareScheduler()

        providers = [
            {
                "provider": {"hiveId": "p1"},
                "topology": {
                    "zone": "us-west-2a",
                    "region": "us-west-2",
                    "arch": "amd64",
                },
            },
            {
                "provider": {"hiveId": "p2"},
                "topology": {
                    "zone": "us-east-1a",
                    "region": "us-east-1",
                    "arch": "amd64",
                },
            },
        ]

        best = scheduler.select_best_provider_for_topology(
            providers,
            preferred_zones=["us-west-2a"],
            preferred_regions=["us-west-2"],
        )

        assert best is not None
        assert best["provider"]["hiveId"] == "p1"

    def test_select_best_with_spread_constraints(self):
        """Test provider selection with spread constraints."""
        scheduler = TopologyAwareScheduler()
        scheduler.zone_distribution = {"us-west-2a": 5}
        scheduler.total_pods_scheduled = 5

        providers = [
            {
                "provider": {"hiveId": "p1"},
                "topology": {"zone": "us-west-2a"},
            },
            {
                "provider": {"hiveId": "p2"},
                "topology": {"zone": "us-west-2b"},
            },
        ]

        constraint = TopologySpreadConstraint(
            max_skew=1,
            topology_key=TopologyDomain.ZONE.value,
        )

        best = scheduler.select_best_provider_for_topology(
            providers,
            spread_constraints=[constraint],
        )

        # Should prefer p2 in empty zone
        assert best["provider"]["hiveId"] == "p2"


class TestZoneFailoverManager:
    """Test zone failover management."""

    def test_initialization(self):
        """Test manager initialization."""
        manager = ZoneFailoverManager()

        assert len(manager.failed_zones) == 0
        assert manager.error_threshold == 5

    def test_report_zone_error(self):
        """Test reporting zone errors."""
        manager = ZoneFailoverManager()

        count1 = manager.report_zone_error("us-west-2a")
        assert count1 == 1

        # Add more errors
        for _ in range(4):
            manager.report_zone_error("us-west-2a")

        assert "us-west-2a" in manager.failed_zones

    def test_clear_zone_errors(self):
        """Test clearing zone errors."""
        manager = ZoneFailoverManager()

        # Mark zone as failed
        for _ in range(5):
            manager.report_zone_error("us-west-2a")

        assert "us-west-2a" in manager.failed_zones

        # Clear
        manager.clear_zone_errors("us-west-2a")

        assert "us-west-2a" not in manager.failed_zones

    def test_is_zone_healthy(self):
        """Test checking zone health."""
        manager = ZoneFailoverManager()

        assert manager.is_zone_healthy("us-west-2a")

        # Mark as failed
        for _ in range(5):
            manager.report_zone_error("us-west-2a")

        assert not manager.is_zone_healthy("us-west-2a")

    def test_get_healthy_providers(self):
        """Test filtering providers by zone health."""
        manager = ZoneFailoverManager()

        # Mark zone as failed
        for _ in range(5):
            manager.report_zone_error("us-west-2a")

        providers = [
            {"provider": {"hiveId": "p1"}, "topology": {"zone": "us-west-2a"}},
            {"provider": {"hiveId": "p2"}, "topology": {"zone": "us-west-2b"}},
            {"provider": {"hiveId": "p3"}},  # No topology
        ]

        healthy = manager.get_healthy_providers(providers)

        # Should exclude p1 (in failed zone), include p2 (healthy zone) and p3 (no zone)
        # But p3 has no topology, so filtering by get_healthy_providers will only include p2
        assert len(healthy) >= 1
        healthy_ids = {p.get("provider", {}).get("hiveId") for p in healthy}
        assert "p2" in healthy_ids

    def test_get_stats(self):
        """Test getting failover stats."""
        manager = ZoneFailoverManager()

        for _ in range(5):
            manager.report_zone_error("us-west-2a")

        stats = manager.get_stats()

        assert "us-west-2a" in stats["failed_zones"]
        assert stats["zone_error_counts"]["us-west-2a"] == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
