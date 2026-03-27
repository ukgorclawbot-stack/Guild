"""Comprehensive tests for MeshDirectoryCoordinator (Phase 4).

Test categories:
- Initialization and basic operations
- Advertisement ingestion and updates
- TTL expiry logic
- Query APIs (get_providers, get_capabilities)
- Storage indices consistency
- Statistics and introspection
- Contract roundtrip conversions
- Edge cases and error handling
"""

import pytest
from datetime import datetime, timedelta, timezone
from core.mesh_directory_coordinator import (
    MeshDirectoryCoordinator,
    ProviderRef,
    ProviderEntry,
    ContractRef,
)


class TestProviderRef:
    """Tests for ProviderRef data class."""

    def test_provider_key_format(self):
        """Test provider_key property returns correct format."""
        ref = ProviderRef(
            hive_id="local",
            instance_id="dev-01",
            component_id="screen.plugin",
        )
        assert ref.provider_key == "local/dev-01/screen.plugin"

    def test_to_dict_with_all_fields(self):
        """Test to_dict includes all optional fields when present."""
        ref = ProviderRef(
            hive_id="local",
            instance_id="dev-01",
            component_id="screen.plugin",
            node_id="node-123",
            endpoint="http://localhost:8080",
        )
        d = ref.to_dict()
        assert d["hiveId"] == "local"
        assert d["instanceId"] == "dev-01"
        assert d["componentId"] == "screen.plugin"
        assert d["nodeId"] == "node-123"
        assert d["endpoint"] == "http://localhost:8080"

    def test_to_dict_without_optional_fields(self):
        """Test to_dict excludes optional fields when absent."""
        ref = ProviderRef(
            hive_id="local",
            instance_id="dev-01",
            component_id="screen.plugin",
        )
        d = ref.to_dict()
        assert "nodeId" not in d
        assert "endpoint" not in d

    def test_from_dict_roundtrip(self):
        """Test from_dict creates equivalent object to original."""
        original = ProviderRef(
            hive_id="merlin",
            instance_id="prod-02",
            component_id="memory.store",
            node_id="node-456",
        )
        d = original.to_dict()
        restored = ProviderRef.from_dict(d)
        assert restored.hive_id == original.hive_id
        assert restored.instance_id == original.instance_id
        assert restored.component_id == original.component_id
        assert restored.node_id == original.node_id
        assert restored.provider_key == original.provider_key


class TestProviderEntry:
    """Tests for ProviderEntry data class."""

    def test_expires_at_calculation(self):
        """Test expires_at property computes correct timestamp."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        entry = ProviderEntry(
            capability_id="screen.capture@1.0.0",
            provider=ProviderRef(
                hive_id="local",
                instance_id="dev-01",
                component_id="plugin.screen",
            ),
            transports=["event_bus"],
            emitted_utc=now,
            ttl_sec=30,
        )
        expected = now + timedelta(seconds=30)
        assert entry.expires_at == expected

    def test_is_valid_at_emission_time(self):
        """Test is_valid returns True at emission time."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        entry = ProviderEntry(
            capability_id="screen.capture@1.0.0",
            provider=ProviderRef(
                hive_id="local",
                instance_id="dev-01",
                component_id="plugin.screen",
            ),
            transports=["event_bus"],
            emitted_utc=now,
            ttl_sec=30,
        )
        assert entry.is_valid(now) is True

    def test_is_valid_before_expiry(self):
        """Test is_valid returns True before expiry."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        entry = ProviderEntry(
            capability_id="screen.capture@1.0.0",
            provider=ProviderRef(
                hive_id="local",
                instance_id="dev-01",
                component_id="plugin.screen",
            ),
            transports=["event_bus"],
            emitted_utc=now,
            ttl_sec=30,
        )
        check_time = now + timedelta(seconds=15)
        assert entry.is_valid(check_time) is True

    def test_is_valid_after_expiry(self):
        """Test is_valid returns False after expiry."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        entry = ProviderEntry(
            capability_id="screen.capture@1.0.0",
            provider=ProviderRef(
                hive_id="local",
                instance_id="dev-01",
                component_id="plugin.screen",
            ),
            transports=["event_bus"],
            emitted_utc=now,
            ttl_sec=30,
        )
        check_time = now + timedelta(seconds=31)
        assert entry.is_valid(check_time) is False

    def test_is_valid_at_exact_expiry(self):
        """Test is_valid boundary: valid at exact expiry timestamp."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        entry = ProviderEntry(
            capability_id="screen.capture@1.0.0",
            provider=ProviderRef(
                hive_id="local",
                instance_id="dev-01",
                component_id="plugin.screen",
            ),
            transports=["event_bus"],
            emitted_utc=now,
            ttl_sec=30,
        )
        check_time = now + timedelta(seconds=30)
        assert entry.is_valid(check_time) is True

    def test_from_advertisement_minimal(self):
        """Test from_advertisement with minimal required fields."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        ad = {
            "capabilityId": "screen.capture@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin.screen",
            },
            "transports": ["event_bus"],
            "emittedUtc": now.isoformat(),
            "ttlSec": 30,
        }
        entry = ProviderEntry.from_advertisement(ad)
        assert entry.capability_id == "screen.capture@1.0.0"
        assert entry.provider.provider_key == "local/dev-01/plugin.screen"
        assert entry.ttl_sec == 30
        assert entry.contracts == []
        assert entry.labels == {}

    def test_from_advertisement_with_contracts(self):
        """Test from_advertisement with contract references."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        ad = {
            "capabilityId": "screen.capture@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin.screen",
            },
            "transports": ["event_bus"],
            "emittedUtc": now.isoformat(),
            "ttlSec": 30,
            "contracts": [
                {
                    "id": "https://aas.local/contracts/snapshot/v1",
                    "name": "snapshot",
                    "version": "1.0.0",
                    "direction": "produces",
                }
            ],
        }
        entry = ProviderEntry.from_advertisement(ad)
        assert len(entry.contracts) == 1
        assert entry.contracts[0].name == "snapshot"

    def test_to_dict_roundtrip(self):
        """Test to_dict produces serializable output."""
        now = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        entry = ProviderEntry(
            capability_id="screen.capture@1.0.0",
            provider=ProviderRef(
                hive_id="local",
                instance_id="dev-01",
                component_id="plugin.screen",
            ),
            transports=["event_bus", "nats"],
            emitted_utc=now,
            ttl_sec=30,
            labels={"region": "local"},
        )
        d = entry.to_dict()
        assert d["capabilityId"] == "screen.capture@1.0.0"
        assert d["transports"] == ["event_bus", "nats"]
        assert d["ttlSec"] == 30
        assert d["labels"]["region"] == "local"
        assert "expiresAt" in d


class TestMeshDirectoryCoordinator:
    """Tests for MeshDirectoryCoordinator."""

    @pytest.fixture
    def coordinator(self) -> MeshDirectoryCoordinator:
        """Fixture: create a fresh coordinator for each test."""
        return MeshDirectoryCoordinator()

    @pytest.fixture
    def base_time(self) -> datetime:
        """Fixture: base time for consistent testing."""
        return datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)

    @pytest.fixture
    def sample_advertisement(self, base_time: datetime) -> dict:
        """Fixture: sample advertisement."""
        return {
            "capabilityId": "screen.capture@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin.screen",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }

    def test_initialization(
        self, coordinator: MeshDirectoryCoordinator, base_time: datetime
    ):
        """Test coordinator initializes with empty state."""
        stats = coordinator.get_stats(base_time)
        assert stats["total_entries"] == 0
        assert stats["unique_providers"] == 0
        assert stats["unique_capabilities"] == 0

    def test_ingest_single_advertisement(
        self,
        coordinator: MeshDirectoryCoordinator,
        sample_advertisement: dict,
        base_time: datetime,
    ):
        """Test ingesting a single advertisement."""
        coordinator.ingest_advertisement(sample_advertisement)
        stats = coordinator.get_stats(base_time)
        assert stats["total_entries"] == 1
        assert stats["unique_providers"] == 1
        assert stats["unique_capabilities"] == 1

    def test_get_providers_returns_valid_entry(
        self,
        coordinator: MeshDirectoryCoordinator,
        sample_advertisement: dict,
        base_time: datetime,
    ):
        """Test get_providers returns valid entries."""
        coordinator.ingest_advertisement(sample_advertisement)
        providers = coordinator.get_providers("screen.capture@1.0.0", base_time)
        assert len(providers) == 1
        assert providers[0].provider.instance_id == "dev-01"

    def test_get_providers_excludes_expired(
        self,
        coordinator: MeshDirectoryCoordinator,
        sample_advertisement: dict,
        base_time: datetime,
    ):
        """Test get_providers excludes expired entries."""
        coordinator.ingest_advertisement(sample_advertisement)
        # Query after TTL expires
        future = base_time + timedelta(seconds=31)
        providers = coordinator.get_providers("screen.capture@1.0.0", future)
        assert len(providers) == 0

    def test_get_providers_unknown_capability(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test get_providers returns empty list for unknown capability."""
        providers = coordinator.get_providers("unknown.capability@1.0.0", base_time)
        assert providers == []

    def test_refresh_overwrites_older(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test that newer advertisement replaces older from same provider."""
        ad1 = {
            "capabilityId": "screen.capture@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin.screen",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }
        ad2 = {
            "capabilityId": "screen.capture@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin.screen",
            },
            "transports": ["event_bus", "nats"],
            "emittedUtc": (base_time + timedelta(seconds=5)).isoformat(),
            "ttlSec": 60,
        }
        coordinator.ingest_advertisement(ad1)
        coordinator.ingest_advertisement(ad2)

        providers = coordinator.get_providers("screen.capture@1.0.0", base_time)
        assert len(providers) == 1
        assert providers[0].ttl_sec == 60
        assert "nats" in providers[0].transports

    def test_multiple_providers_same_capability(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test multiple providers for same capability."""
        ad1 = {
            "capabilityId": "memory.store@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "memory.plugin",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }
        ad2 = {
            "capabilityId": "memory.store@1.0.0",
            "provider": {
                "hiveId": "merlin",
                "instanceId": "prod-02",
                "componentId": "memory.plugin",
            },
            "transports": ["nats"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }
        coordinator.ingest_advertisement(ad1)
        coordinator.ingest_advertisement(ad2)

        providers = coordinator.get_providers("memory.store@1.0.0", base_time)
        assert len(providers) == 2
        # Should be sorted by provider_key
        assert providers[0].provider.hive_id == "local"
        assert providers[1].provider.hive_id == "merlin"

    def test_get_providers_stable_ordering(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test get_providers returns results in stable order."""
        ads = [
            {
                "capabilityId": "test@1.0.0",
                "provider": {
                    "hiveId": "hive" + str(i),
                    "instanceId": "inst" + str(i),
                    "componentId": "comp" + str(i),
                },
                "transports": ["event_bus"],
                "emittedUtc": base_time.isoformat(),
                "ttlSec": 30,
            }
            for i in range(5)
        ]
        for ad in ads:
            coordinator.ingest_advertisement(ad)

        # Multiple queries should return same order
        providers1 = coordinator.get_providers("test@1.0.0", base_time)
        providers2 = coordinator.get_providers("test@1.0.0", base_time)

        assert len(providers1) == len(providers2) == 5
        for p1, p2 in zip(providers1, providers2):
            assert p1.provider.provider_key == p2.provider.provider_key

    def test_get_capabilities(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test get_capabilities returns capabilities for a provider."""
        ads = [
            {
                "capabilityId": f"cap{i}@1.0.0",
                "provider": {
                    "hiveId": "local",
                    "instanceId": "dev-01",
                    "componentId": "plugin",
                },
                "transports": ["event_bus"],
                "emittedUtc": base_time.isoformat(),
                "ttlSec": 30,
            }
            for i in range(3)
        ]
        for ad in ads:
            coordinator.ingest_advertisement(ad)

        caps = coordinator.get_capabilities("local/dev-01/plugin", base_time)
        assert len(caps) == 3
        assert all("@1.0.0" in cap for cap in caps)

    def test_get_capabilities_excludes_expired(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test get_capabilities excludes expired entries."""
        ad = {
            "capabilityId": "cap@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }
        coordinator.ingest_advertisement(ad)

        future = base_time + timedelta(seconds=31)
        caps = coordinator.get_capabilities("local/dev-01/plugin", future)
        assert len(caps) == 0

    def test_clean_expired_removes_entries(
        self,
        coordinator: MeshDirectoryCoordinator,
        sample_advertisement: dict,
        base_time: datetime,
    ):
        """Test clean_expired removes TTL-expired entries."""
        coordinator.ingest_advertisement(sample_advertisement)
        assert coordinator.get_stats(base_time)["total_entries"] == 1

        # Clean after TTL expires
        future = base_time + timedelta(seconds=31)
        removed = coordinator.clean_expired(future)

        assert removed == 1
        assert coordinator.get_stats(future)["total_entries"] == 0

    def test_clean_expired_preserves_valid(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test clean_expired preserves non-expired entries."""
        ad1 = {
            "capabilityId": "cap1@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "p1",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 10,  # Expires at +10s
        }
        ad2 = {
            "capabilityId": "cap2@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "p2",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 60,  # Expires at +60s
        }
        coordinator.ingest_advertisement(ad1)
        coordinator.ingest_advertisement(ad2)

        # Clean at +20s (ad1 expired, ad2 valid)
        clean_time = base_time + timedelta(seconds=20)
        removed = coordinator.clean_expired(clean_time)

        assert removed == 1
        assert coordinator.get_stats(clean_time)["total_entries"] == 1
        caps = coordinator.get_providers("cap2@1.0.0", clean_time)
        assert len(caps) == 1

    def test_list_entries_all(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test list_entries returns all valid entries."""
        ads = [
            {
                "capabilityId": f"cap{i}@1.0.0",
                "provider": {
                    "hiveId": "local",
                    "instanceId": f"dev-{i:02d}",
                    "componentId": "plugin",
                },
                "transports": ["event_bus"],
                "emittedUtc": base_time.isoformat(),
                "ttlSec": 30,
            }
            for i in range(3)
        ]
        for ad in ads:
            coordinator.ingest_advertisement(ad)

        entries = coordinator.list_entries(now=base_time)
        assert len(entries) == 3

    def test_list_entries_filtered_by_capability(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test list_entries filtered by capability_id."""
        ad1 = {
            "capabilityId": "cap1@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "p1",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }
        ad2 = {
            "capabilityId": "cap2@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "p2",
            },
            "transports": ["event_bus"],
            "emittedUtc": base_time.isoformat(),
            "ttlSec": 30,
        }
        coordinator.ingest_advertisement(ad1)
        coordinator.ingest_advertisement(ad2)

        entries = coordinator.list_entries(
            capability_id="cap1@1.0.0",
            now=base_time,
        )
        assert len(entries) == 1
        assert entries[0].capability_id == "cap1@1.0.0"

    def test_get_stats_accuracy(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test get_stats returns accurate statistics."""
        ads = [
            {
                "capabilityId": "mem@1.0.0",
                "provider": {
                    "hiveId": "local",
                    "instanceId": f"inst-{i}",
                    "componentId": "plugin",
                },
                "transports": ["event_bus"],
                "emittedUtc": base_time.isoformat(),
                "ttlSec": 30,
            }
            for i in range(3)
        ]
        for ad in ads:
            coordinator.ingest_advertisement(ad)

        stats = coordinator.get_stats(base_time)
        assert stats["total_entries"] == 3
        assert stats["unique_providers"] == 3
        assert stats["unique_capabilities"] == 1
        assert stats["by_capability"]["mem@1.0.0"] == 3

    def test_rfc3339_parsing(
        self,
        coordinator: MeshDirectoryCoordinator,
    ):
        """Test RFC3339 timestamp parsing in advertisements."""
        ad = {
            "capabilityId": "test@1.0.0",
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin",
            },
            "transports": ["event_bus"],
            "emittedUtc": "2026-02-06T12:00:00Z",
            "ttlSec": 30,
        }
        coordinator.ingest_advertisement(ad)

        base_time = datetime(2026, 2, 6, 12, 0, 0, tzinfo=timezone.utc)
        providers = coordinator.get_providers("test@1.0.0", base_time)
        assert len(providers) == 1

    def test_ingest_missing_required_field(
        self,
        coordinator: MeshDirectoryCoordinator,
    ):
        """Test ingest gracefully handles missing required fields."""
        ad = {
            # Missing capabilityId
            "provider": {
                "hiveId": "local",
                "instanceId": "dev-01",
                "componentId": "plugin",
            },
            "transports": ["event_bus"],
            "emittedUtc": "2026-02-06T12:00:00Z",
            "ttlSec": 30,
        }
        # Should not raise; just log and skip
        coordinator.ingest_advertisement(ad)
        assert coordinator.get_stats()["total_entries"] == 0

    def test_multiple_provider_keys_concurrent_operations(
        self,
        coordinator: MeshDirectoryCoordinator,
        base_time: datetime,
    ):
        """Test coordinator maintains consistency with concurrent operations."""
        # Simulate multiple ingestions and queries
        for i in range(5):
            ad = {
                "capabilityId": f"cap{i % 2}@1.0.0",
                "provider": {
                    "hiveId": f"hive{i}",
                    "instanceId": f"inst{i}",
                    "componentId": f"comp{i}",
                },
                "transports": ["event_bus"],
                "emittedUtc": base_time.isoformat(),
                "ttlSec": 30,
            }
            coordinator.ingest_advertisement(ad)

        # Verify consistency
        all_entries = coordinator.list_entries(now=base_time)
        assert len(all_entries) == 5

        cap0_entries = coordinator.list_entries(
            capability_id="cap0@1.0.0",
            now=base_time,
        )
        cap1_entries = coordinator.list_entries(
            capability_id="cap1@1.0.0",
            now=base_time,
        )
        assert len(cap0_entries) + len(cap1_entries) == 5
