"""
Track 4: Cross-Cluster Deduplication Tests

Tests for:
- Dedup entry management
- Cross-cluster duplicate detection
- TTL-based expiration
- Local and distributed caching
- Cleanup operations
"""

import pytest
import asyncio
from datetime import datetime, timedelta

from kernel.distributed.cluster_dedup import (
    DedupEntry,
    ClusterDeduplicator,
    DistributedDedup,
    DedupKeyGenerator,
)
from kernel.distributed.jetstream_integration import JetStreamClient, JetStreamConfig


class TestDedupEntry:
    """Test DedupEntry operations"""

    def test_entry_creation(self):
        """Test creating dedup entry"""
        entry = DedupEntry(incident_id="incident1", cluster_node_id="node1")

        assert entry.incident_id == "incident1"
        assert entry.cluster_node_id == "node1"
        assert not entry.is_expired()

    def test_entry_expiration(self):
        """Test dedup entry expiration"""
        entry = DedupEntry(
            incident_id="incident1",
            cluster_node_id="node1",
            expires_at=datetime.utcnow() - timedelta(seconds=1),
        )

        assert entry.is_expired()

    def test_entry_remaining_time(self):
        """Test calculating remaining TTL"""
        now = datetime.utcnow()
        entry = DedupEntry(
            incident_id="incident1",
            cluster_node_id="node1",
            expires_at=now + timedelta(seconds=60),
        )

        remaining = entry.remaining_seconds()
        assert 59 <= remaining <= 60

    def test_entry_serialization(self):
        """Test serializing entry to dictionary"""
        entry = DedupEntry(
            incident_id="incident1", cluster_node_id="node1", fingerprint="hash123"
        )
        data = entry.to_dict()

        assert data["incident_id"] == "incident1"
        assert data["cluster_node_id"] == "node1"
        assert data["fingerprint"] == "hash123"


class TestDedupKeyGenerator:
    """Test DedupKeyGenerator operations"""

    def test_generate_key(self):
        """Test generating dedup key"""
        gen = DedupKeyGenerator()
        key = gen.generate_key("incident1")

        assert key == "dedup:incident:incident1"

    def test_generate_fingerprint(self):
        """Test generating fingerprint"""
        gen = DedupKeyGenerator()
        data = {"type": "incident", "severity": "high"}
        fingerprint = gen.generate_fingerprint(data)

        assert fingerprint is not None
        assert len(fingerprint) == 64  # SHA256 hex length

    def test_fingerprint_consistency(self):
        """Test fingerprint is consistent for same data"""
        gen = DedupKeyGenerator()
        data = {"type": "incident", "severity": "high"}

        fp1 = gen.generate_fingerprint(data)
        fp2 = gen.generate_fingerprint(data)

        assert fp1 == fp2

    def test_fingerprint_differs_for_different_data(self):
        """Test fingerprint differs for different data"""
        gen = DedupKeyGenerator()
        data1 = {"type": "incident", "severity": "high"}
        data2 = {"type": "incident", "severity": "low"}

        fp1 = gen.generate_fingerprint(data1)
        fp2 = gen.generate_fingerprint(data2)

        assert fp1 != fp2


class TestClusterDeduplicator:
    """Test ClusterDeduplicator operations"""

    @pytest.mark.asyncio
    async def test_deduplicator_creation(self):
        """Test creating deduplicator"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        dedup = ClusterDeduplicator(js_client, "node1")

        assert dedup.cluster_node_id == "node1"
        assert dedup.ttl_seconds == 3600

    @pytest.mark.asyncio
    async def test_record_and_check_duplicate(self):
        """Test recording and checking for duplicates"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)
        await js_client.connect()

        dedup = ClusterDeduplicator(js_client, "node1")

        # First time should not be duplicate
        is_dup = await dedup.check_duplicate("incident1")
        assert not is_dup

        # Record the incident
        await dedup.record_seen("incident1")

        # Second time should be duplicate
        is_dup = await dedup.check_duplicate("incident1")
        assert is_dup

        await js_client.disconnect()

    @pytest.mark.asyncio
    async def test_expired_entry_not_duplicate(self):
        """Test expired entries are not considered duplicates"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)
        await js_client.connect()

        dedup = ClusterDeduplicator(js_client, "node1")

        # Record with immediate expiration
        entry = DedupEntry(
            incident_id="incident1",
            cluster_node_id="node1",
            expires_at=datetime.utcnow() - timedelta(seconds=1),
        )
        dedup._local_dedup["incident1"] = entry

        # Should not be duplicate (expired)
        is_dup = await dedup.check_duplicate("incident1")
        assert not is_dup

        await js_client.disconnect()

    @pytest.mark.asyncio
    async def test_record_with_fingerprint(self):
        """Test recording incident with fingerprint"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)
        await js_client.connect()

        dedup = ClusterDeduplicator(js_client, "node1")

        incident_data = {"type": "crash", "service": "api"}
        entry = await dedup.record_seen("incident1", incident_data)

        assert entry.fingerprint is not None

        await js_client.disconnect()

    @pytest.mark.asyncio
    async def test_cleanup_expired_entries(self):
        """Test cleaning up expired entries"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)
        await js_client.connect()

        dedup = ClusterDeduplicator(js_client, "node1")

        # Add some entries
        for i in range(5):
            await dedup.record_seen(f"incident{i}")

        assert dedup.get_local_cache_size() == 5

        # Expire some entries manually
        for i in range(3):
            incident_id = f"incident{i}"
            dedup._local_dedup[incident_id].expires_at = datetime.utcnow() - timedelta(
                seconds=1
            )

        # Clean up
        cleaned = await dedup.cleanup_expired()

        assert cleaned == 3
        assert dedup.get_local_cache_size() == 2

        await js_client.disconnect()

    @pytest.mark.asyncio
    async def test_clear_local_cache(self):
        """Test clearing local cache"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        dedup = ClusterDeduplicator(js_client, "node1")

        # Add some entries
        for i in range(5):
            await dedup.record_seen(f"incident{i}")

        assert dedup.get_local_cache_size() == 5

        # Clear cache
        dedup.clear_local_cache()

        assert dedup.get_local_cache_size() == 0


class TestDistributedDedup:
    """Test DistributedDedup operations"""

    @pytest.mark.asyncio
    async def test_check_duplicate_across_cluster(self):
        """Test checking for duplicates across cluster"""
        js_config = JetStreamConfig()
        js_client1 = JetStreamClient(config=js_config, use_mock=True)
        js_client2 = JetStreamClient(config=js_config, use_mock=True)

        await js_client1.connect()
        await js_client2.connect()

        dedup1 = ClusterDeduplicator(js_client1, "node1")
        dedup2 = ClusterDeduplicator(js_client2, "node2")

        distributed = DistributedDedup({"node1": dedup1, "node2": dedup2})

        # Record on node1
        await dedup1.record_seen("incident1")

        # Check on distributed - should find it
        is_dup, node_id = await distributed.check_duplicate_across_cluster("incident1")
        assert is_dup
        assert node_id == "node1"

        await js_client1.disconnect()
        await js_client2.disconnect()

    @pytest.mark.asyncio
    async def test_record_across_cluster(self):
        """Test recording incident on specific node"""
        js_config = JetStreamConfig()
        js_client1 = JetStreamClient(config=js_config, use_mock=True)
        js_client2 = JetStreamClient(config=js_config, use_mock=True)

        dedup1 = ClusterDeduplicator(js_client1, "node1")
        dedup2 = ClusterDeduplicator(js_client2, "node2")

        distributed = DistributedDedup({"node1": dedup1, "node2": dedup2})

        # Record on node2
        entry = await distributed.record_across_cluster("incident1", "node2")

        assert entry.cluster_node_id == "node2"

    @pytest.mark.asyncio
    async def test_cleanup_all_nodes(self):
        """Test cleanup across all nodes"""
        js_config = JetStreamConfig()
        js_client1 = JetStreamClient(config=js_config, use_mock=True)
        js_client2 = JetStreamClient(config=js_config, use_mock=True)

        dedup1 = ClusterDeduplicator(js_client1, "node1")
        dedup2 = ClusterDeduplicator(js_client2, "node2")

        distributed = DistributedDedup({"node1": dedup1, "node2": dedup2})

        # Add entries to both nodes
        for i in range(3):
            await dedup1.record_seen(f"incident{i}")
        for i in range(2):
            await dedup2.record_seen(f"incident{i}_node2")

        # Expire some entries
        for i in range(2):
            dedup1._local_dedup[f"incident{i}"].expires_at = (
                datetime.utcnow() - timedelta(seconds=1)
            )

        # Cleanup all
        results = await distributed.cleanup_all()

        assert "node1" in results
        assert "node2" in results
        assert results["node1"] >= 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
