"""Tests for mesh persistence, version negotiation, and scheduling hints.

Test coverage:
- MeshDirectoryPersistence: SQLite operations, TTL expiry, stats
- VersionRange: Semver parsing, range matching, resolution
- SchedulingScorer: Provider scoring, affinity matching, weights
"""

import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

# Import modules
from core.mesh_directory_persistence import MeshDirectoryPersistence
from core.mesh_version_negotiation import Version, VersionRange, VersionResolver
from core.mesh_scheduling_hints import SchedulingHints, ProviderScore, SchedulingScorer


class TestMeshDirectoryPersistence:
    """Test SQLite persistence layer."""

    def test_initialization(self):
        """Test database initialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            persistence = MeshDirectoryPersistence(str(db_path))
            assert db_path.exists()

    def test_store_and_retrieve_advertisement(self):
        """Test storing and retrieving advertisements."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = MeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            now = datetime.now(timezone.utc)
            capability_id = "test-capability"
            provider_key = "hive1/instance1/component1"

            payload = {
                "capabilityId": capability_id,
                "provider": {
                    "hiveId": "hive1",
                    "instanceId": "instance1",
                    "componentId": "component1",
                },
                "transports": ["nats"],
                "emittedUtc": now.isoformat(),
                "ttlSec": 300,
            }

            # Store advertisement
            ad_id = persistence.store_advertisement(
                capability_id=capability_id,
                provider_key=provider_key,
                payload=payload,
                emitted_utc=now,
                ttl_sec=300,
            )

            assert ad_id is not None

            # Retrieve providers
            providers = persistence.get_providers(capability_id, now)
            assert len(providers) == 1
            assert providers[0]["capabilityId"] == capability_id

    def test_ttl_expiry(self):
        """Test that expired entries are not returned."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = MeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            now = datetime.now(timezone.utc)
            past = now - timedelta(seconds=100)  # Expired

            capability_id = "test-capability"
            provider_key = "hive1/instance1/component1"

            payload = {
                "capabilityId": capability_id,
                "provider": {
                    "hiveId": "hive1",
                    "instanceId": "instance1",
                    "componentId": "component1",
                },
                "transports": ["nats"],
                "emittedUtc": past.isoformat(),
                "ttlSec": 50,  # Expired
            }

            persistence.store_advertisement(
                capability_id=capability_id,
                provider_key=provider_key,
                payload=payload,
                emitted_utc=past,
                ttl_sec=50,
            )

            # Query at current time should return empty
            providers = persistence.get_providers(capability_id, now)
            assert len(providers) == 0

    def test_get_capabilities_for_provider(self):
        """Test querying capabilities by provider."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = MeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            now = datetime.now(timezone.utc)
            provider_key = "hive1/instance1/component1"

            # Store two capabilities from same provider
            for cap_id in ["capability1", "capability2"]:
                payload = {
                    "capabilityId": cap_id,
                    "provider": {
                        "hiveId": "hive1",
                        "instanceId": "instance1",
                        "componentId": "component1",
                    },
                    "transports": ["nats"],
                    "emittedUtc": now.isoformat(),
                    "ttlSec": 300,
                }

                persistence.store_advertisement(
                    capability_id=cap_id,
                    provider_key=provider_key,
                    payload=payload,
                    emitted_utc=now,
                    ttl_sec=300,
                )

            # Retrieve capabilities
            capabilities = persistence.get_capabilities(provider_key, now)
            assert len(capabilities) == 2
            assert "capability1" in capabilities
            assert "capability2" in capabilities

    def test_clean_expired(self):
        """Test cleaning expired entries."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = MeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            now = datetime.now(timezone.utc)
            past = now - timedelta(seconds=100)

            # Store expired and valid entries
            persistence.store_advertisement(
                capability_id="expired-cap",
                provider_key="hive1/instance1/component1",
                payload={"capabilityId": "expired-cap"},
                emitted_utc=past,
                ttl_sec=50,  # Expired
            )

            persistence.store_advertisement(
                capability_id="valid-cap",
                provider_key="hive1/instance1/component1",
                payload={"capabilityId": "valid-cap"},
                emitted_utc=now,
                ttl_sec=300,
            )

            # Clean expired
            deleted = persistence.clean_expired(now)
            assert deleted == 1

    def test_get_stats(self):
        """Test getting statistics."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = MeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            now = datetime.now(timezone.utc)

            # Store entries
            for i in range(3):
                persistence.store_advertisement(
                    capability_id=f"capability{i}",
                    provider_key=f"hive{i}/instance{i}/component{i}",
                    payload={"capabilityId": f"capability{i}"},
                    emitted_utc=now,
                    ttl_sec=300,
                )

            stats = persistence.get_stats(now)
            assert stats["valid_entries"] == 3
            assert stats["unique_capabilities"] == 3
            assert stats["unique_providers"] == 3

    def test_delete_by_provider(self):
        """Test deleting all entries from a provider."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = MeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            now = datetime.now(timezone.utc)
            provider_key = "hive1/instance1/component1"

            # Store entries
            for i in range(3):
                persistence.store_advertisement(
                    capability_id=f"capability{i}",
                    provider_key=provider_key,
                    payload={"capabilityId": f"capability{i}"},
                    emitted_utc=now,
                    ttl_sec=300,
                )

            # Delete
            deleted = persistence.delete_by_provider(provider_key)
            assert deleted == 3

            # Verify deleted
            capabilities = persistence.get_capabilities(provider_key, now)
            assert len(capabilities) == 0


class TestVersionNegotiation:
    """Test semver version parsing and matching."""

    def test_version_parsing(self):
        """Test parsing semver strings."""
        v = Version.parse("1.2.3")
        assert v.major == 1
        assert v.minor == 2
        assert v.patch == 3
        assert v.prerelease is None
        assert v.metadata is None

    def test_version_with_prerelease(self):
        """Test parsing version with prerelease."""
        v = Version.parse("1.0.0-alpha")
        assert v.major == 1
        assert v.prerelease == "alpha"

    def test_version_with_metadata(self):
        """Test parsing version with metadata."""
        v = Version.parse("1.0.0+build.1")
        assert v.metadata == "build.1"

    def test_version_comparison(self):
        """Test version comparison."""
        v1 = Version.parse("1.0.0")
        v2 = Version.parse("2.0.0")
        v3 = Version.parse("1.0.0")

        assert v1 < v2
        assert v1 <= v2
        assert v2 > v1
        assert v1 == v3

    def test_caret_range(self):
        """Test caret range (^1.0.0 -> >=1.0.0, <2.0.0)."""
        range_spec = VersionRange("^1.0.0")

        assert range_spec.matches_string("1.0.0")
        assert range_spec.matches_string("1.5.0")
        assert range_spec.matches_string("1.99.99")
        assert not range_spec.matches_string("2.0.0")
        assert not range_spec.matches_string("0.9.0")

    def test_tilde_range(self):
        """Test tilde range (~1.2.0 -> >=1.2.0, <1.3.0)."""
        range_spec = VersionRange("~1.2.0")

        assert range_spec.matches_string("1.2.0")
        assert range_spec.matches_string("1.2.5")
        assert not range_spec.matches_string("1.3.0")
        assert not range_spec.matches_string("1.1.0")

    def test_complex_range(self):
        """Test complex range (>=1.0.0 <2.0.0)."""
        range_spec = VersionRange(">=1.0.0 <2.0.0")

        assert range_spec.matches_string("1.0.0")
        assert range_spec.matches_string("1.5.0")
        assert not range_spec.matches_string("2.0.0")

    def test_dash_range(self):
        """Test dash range (1.0.0 - 2.0.0)."""
        range_spec = VersionRange("1.0.0 - 2.0.0")

        assert range_spec.matches_string("1.0.0")
        assert range_spec.matches_string("1.5.0")
        assert range_spec.matches_string("2.0.0")

    def test_version_resolver_find_compatible(self):
        """Test finding best compatible version."""
        available = ["1.0.0", "1.5.0", "2.0.0", "1.2.0"]

        result = VersionResolver.find_compatible("^1.0.0", available)
        assert result == "1.5.0"  # Best match in range

    def test_version_resolver_is_compatible(self):
        """Test checking compatibility."""
        assert VersionResolver.is_compatible("^1.0.0", "1.5.0")
        assert not VersionResolver.is_compatible("^1.0.0", "2.0.0")


class TestSchedulingHints:
    """Test scheduling hints and scoring."""

    def test_scheduling_hints_validation(self):
        """Test hint validation."""
        hints = SchedulingHints(cost=50, latency_ms=100)
        assert hints.validate()

        # Invalid cost
        hints = SchedulingHints(cost=150)
        assert not hints.validate()

        # Invalid latency
        hints = SchedulingHints(latency_ms=-10)
        assert not hints.validate()

    def test_scheduling_hints_serialization(self):
        """Test converting to/from dict."""
        hints = SchedulingHints(
            cost=50,
            latency_ms=100,
            affinity={"region": "us-west"},
        )

        data = hints.to_dict()
        assert data["cost"] == 50
        assert data["latencyMs"] == 100
        assert data["affinity"]["region"] == "us-west"

        restored = SchedulingHints.from_dict(data)
        assert restored.cost == 50
        assert restored.latency_ms == 100

    def test_cost_scoring(self):
        """Test cost metric scoring."""
        # Cheap (cost=1)
        score = SchedulingScorer._score_cost(1)
        assert score > 0.9

        # Expensive (cost=100)
        score = SchedulingScorer._score_cost(100)
        assert score < 0.1

        # Unknown
        score = SchedulingScorer._score_cost(None)
        assert score is None

    def test_latency_scoring(self):
        """Test latency metric scoring."""
        # Fast (0ms)
        score = SchedulingScorer._score_latency(0)
        assert score > 0.9

        # Slow (5000ms+)
        score = SchedulingScorer._score_latency(5000)
        assert score < 0.1

        # Unknown
        score = SchedulingScorer._score_latency(None)
        assert score is None

    def test_affinity_scoring(self):
        """Test affinity label matching."""
        matches = SchedulingScorer._count_affinity_matches(
            provider_affinity={"region": "us-west", "tier": "premium"},
            requirements={"region": "us-west"},
        )
        assert matches == 1

        matches = SchedulingScorer._count_affinity_matches(
            provider_affinity={"region": "us-west", "tier": "premium"},
            requirements={"region": "us-east"},
        )
        assert matches == 0

    def test_score_providers(self):
        """Test scoring multiple providers."""
        providers = [
            {
                "provider": {"hiveId": "provider1"},
                "schedulingHints": {
                    "cost": 20,
                    "latencyMs": 50,
                    "affinity": {"region": "us-west"},
                },
            },
            {
                "provider": {"hiveId": "provider2"},
                "schedulingHints": {
                    "cost": 80,
                    "latencyMs": 200,
                },
            },
        ]

        requirements = SchedulingHints(affinity={"region": "us-west"})

        scores = SchedulingScorer.score_providers(providers, requirements)

        # Provider1 should score higher (cheaper, lower latency, affinity match)
        assert scores[0].provider_key == "provider1"
        assert scores[0].score > scores[1].score

    def test_select_best_provider(self):
        """Test selecting best provider."""
        providers = [
            {
                "provider": {"hiveId": "provider1"},
                "schedulingHints": {"cost": 50},
            },
            {
                "provider": {"hiveId": "provider2"},
                "schedulingHints": {"cost": 20},
            },
        ]

        best = SchedulingScorer.select_best(providers)
        assert best["provider"]["hiveId"] == "provider2"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
