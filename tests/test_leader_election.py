"""
Track 2: JetStream-Based Leader Election Tests

Tests for:
- Leader election using JetStream KV store
- Leader lease management and renewal
- Leadership state transitions
- Automatic failover
- Election listener notifications
"""

import pytest
import asyncio
from datetime import datetime, timedelta
import time

from kernel.distributed.leader_election import (
    LeaderElection,
    LeaderLease,
    LeaderCandidate,
    LeaderElectionListener,
)
from kernel.distributed.jetstream_integration import JetStreamClient, JetStreamConfig
from kernel.distributed.cluster import ClusterMembership, NodeInfo
from kernel.distributed.constants import ClusterConfig, NodeState
from kernel.distributed.exceptions import LeaderElectionError


class TestLeaderLease:
    """Test LeaderLease operations"""

    def test_lease_creation(self):
        """Test creating a lease"""
        lease = LeaderLease(leader_id="node1")

        assert lease.leader_id == "node1"
        assert lease.term == 1
        assert not lease.is_expired()

    def test_lease_expiration(self):
        """Test lease expiration"""
        lease = LeaderLease(
            leader_id="node1", expires_at=datetime.utcnow() - timedelta(seconds=1)
        )

        assert lease.is_expired()

    def test_lease_remaining_time(self):
        """Test calculating remaining time"""
        now = datetime.utcnow()
        lease = LeaderLease(leader_id="node1", expires_at=now + timedelta(seconds=30))

        remaining = lease.remaining_seconds()
        assert 29 <= remaining <= 30

    def test_lease_serialization(self):
        """Test serializing lease to dictionary"""
        lease = LeaderLease(leader_id="node1", term=5)
        data = lease.to_dict()

        assert data["leader_id"] == "node1"
        assert data["term"] == 5
        assert "acquired_at" in data
        assert "expires_at" in data


class TestLeaderCandidate:
    """Test LeaderCandidate operations"""

    def test_candidate_creation(self):
        """Test creating a candidate"""
        node = NodeInfo(node_id="node1", host="localhost", port=8000)
        candidate = LeaderCandidate("node1", node)

        assert candidate.node_id == "node1"
        assert candidate.node == node

    def test_candidate_priority_healthy(self):
        """Test healthy node has high priority"""
        node = NodeInfo(
            node_id="node1", host="localhost", port=8000, state=NodeState.HEALTHY
        )
        candidate = LeaderCandidate("node1", node)

        assert candidate.calculate_priority() == 1.0

    def test_candidate_priority_degraded(self):
        """Test degraded node has lower priority"""
        node = NodeInfo(
            node_id="node1", host="localhost", port=8000, state=NodeState.DEGRADED
        )
        candidate = LeaderCandidate("node1", node)

        assert candidate.calculate_priority() == 0.5

    def test_candidate_priority_unhealthy(self):
        """Test unhealthy node has no priority"""
        node = NodeInfo(
            node_id="node1", host="localhost", port=8000, state=NodeState.UNHEALTHY
        )
        candidate = LeaderCandidate("node1", node)

        assert candidate.calculate_priority() == 0.0


class TestLeaderElection:
    """Test LeaderElection operations"""

    def test_leader_election_creation(self):
        """Test creating leader election"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        election = LeaderElection(cluster, js_client, "node1")

        assert election.node_id == "node1"
        assert not election.is_leader()

    @pytest.mark.asyncio
    async def test_leader_election_start_stop(self):
        """Test starting and stopping leader election"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        election = LeaderElection(cluster, js_client, "node1")

        await election.start()
        assert election._running

        await election.stop()
        assert not election._running

    @pytest.mark.asyncio
    async def test_become_leader(self):
        """Test node becoming leader"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        election = LeaderElection(cluster, js_client, "node1")
        election.election_interval_seconds = 0.1  # Fast election for testing

        await election.start()

        # Give election time to run
        await asyncio.sleep(0.5)

        # Node should become leader
        assert election.is_leader()

        await election.stop()

    @pytest.mark.asyncio
    async def test_leader_lease_information(self):
        """Test retrieving leader lease information"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        election = LeaderElection(cluster, js_client, "node1")
        election.election_interval_seconds = 0.1

        await election.start()
        await asyncio.sleep(0.5)

        lease = election.get_current_leader()
        assert lease is not None
        assert lease.leader_id == "node1"
        assert not lease.is_expired()

        await election.stop()

    @pytest.mark.asyncio
    async def test_election_listener_notification(self):
        """Test election listener notifications"""
        config = ClusterConfig(name="test-cluster", min_nodes=1)
        cluster = ClusterMembership(config)
        cluster.add_node("node1", "localhost", 8000)
        cluster.update_node_state("node1", NodeState.HEALTHY)

        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        election = LeaderElection(cluster, js_client, "node1")
        election.election_interval_seconds = 0.1

        events = []

        class TestListener(LeaderElectionListener):
            def on_leadership_acquired(self, leader_id):
                events.append(("acquired", leader_id))

            def on_leadership_renewed(self, leader_id):
                events.append(("renewed", leader_id))

            def on_leadership_lost(self, leader_id):
                events.append(("lost", leader_id))

        listener = TestListener()
        election.add_listener(listener)

        await election.start()
        await asyncio.sleep(0.5)

        # Should have acquired leadership
        assert any(e[0] == "acquired" for e in events)

        await election.stop()


class TestJetStreamIntegration:
    """Test JetStream integration for leader election"""

    @pytest.mark.asyncio
    async def test_kv_store_operations(self):
        """Test KV store operations"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        await js_client.connect()

        # Test put
        await js_client.kv_put("test_key", {"value": "test"})

        # Test get
        result = await js_client.kv_get("test_key")
        assert result == {"value": "test"}

        # Test delete
        await js_client.kv_delete("test_key")
        result = await js_client.kv_get("test_key")
        assert result is None

        await js_client.disconnect()

    @pytest.mark.asyncio
    async def test_kv_keys_listing(self):
        """Test listing KV store keys"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        await js_client.connect()

        await js_client.kv_put("key1", "value1")
        await js_client.kv_put("key2", "value2")
        await js_client.kv_put("key3", "value3")

        keys = await js_client.kv_keys()
        assert len(keys) == 3
        assert "key1" in keys
        assert "key2" in keys
        assert "key3" in keys

        await js_client.disconnect()

    @pytest.mark.asyncio
    async def test_publish_message(self):
        """Test publishing messages"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        await js_client.connect()

        msg_id = await js_client.publish("test_subject", {"data": "test"})

        assert msg_id is not None
        assert msg_id.startswith("msg_")

        await js_client.disconnect()

    @pytest.mark.asyncio
    async def test_connection_state(self):
        """Test connection state management"""
        js_config = JetStreamConfig()
        js_client = JetStreamClient(config=js_config, use_mock=True)

        assert not js_client.is_connected()

        await js_client.connect()
        assert js_client.is_connected()

        await js_client.disconnect()
        assert not js_client.is_connected()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
