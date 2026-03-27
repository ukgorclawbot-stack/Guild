"""
Test suite for Phase 5 Swarm Membership Coordinator

Tests:
1. TTL expiry logic
2. Deterministic assignment (same inputs = same output)
3. Failover scenarios (primary down, secondaries available)
4. Heartbeat processing
5. Cache invalidation
6. Multi-capability coordination
"""

import pytest
from datetime import datetime, timezone, timedelta
from core.swarm_membership_coordinator import (
    SwarmMembershipCoordinator,
    MemberState,
    ProviderRef,
    ProviderAssignment,
    HealthStatus,
)


class TestSwarmMembershipCoordinator:
    """Test suite for SwarmMembershipCoordinator."""

    @pytest.fixture
    def coordinator(self):
        """Create coordinator instance."""
        return SwarmMembershipCoordinator(
            node_id="coordinator-1",
            instance_id="test-001",
            default_secondaries_count=2,
        )

    def test_initialization(self, coordinator):
        """Test coordinator initialization."""
        assert coordinator.node_id == "coordinator-1"
        assert coordinator.instance_id == "test-001"
        assert coordinator.default_secondaries_count == 2
        assert len(coordinator._members) == 0
        assert len(coordinator._assignments) == 0

    def test_process_single_heartbeat(self, coordinator):
        """Test processing a single heartbeat."""
        heartbeat = {
            "schemaName": "SwarmMembershipHeartbeat",
            "schemaVersion": "1.0.0",
            "emittedUtc": datetime.now(timezone.utc).isoformat(),
            "ttlSec": 30,
            "nodeId": "node-a",
            "instanceId": "instance-1",
            "health": {"status": "ok"},
            "capabilities": ["capability@1.0.0", "screen.capture@1.0.0"],
            "labels": {"region": "local"},
            "weights": {"capability@1.0.0": 1.0},
        }

        member = coordinator.process_heartbeat(heartbeat)

        assert member.node_id == "node-a"
        assert member.instance_id == "instance-1"
        assert member.health_status == HealthStatus.OK
        assert "capability@1.0.0" in member.capabilities
        assert member.ttl_sec == 30
        assert len(coordinator._members) == 1

    def test_ttl_expiry(self, coordinator):
        """Test TTL-based expiry of members."""
        now = datetime.now(timezone.utc)

        heartbeat = {
            "schemaName": "SwarmMembershipHeartbeat",
            "schemaVersion": "1.0.0",
            "emittedUtc": now.isoformat(),
            "ttlSec": 10,
            "nodeId": "node-a",
            "instanceId": "instance-1",
            "health": {"status": "ok"},
            "capabilities": ["capability@1.0.0"],
        }

        member = coordinator.process_heartbeat(heartbeat)
        assert member.is_live(now)

        # Advance time past TTL
        future = now + timedelta(seconds=11)
        assert not member.is_live(future)

    def test_deterministic_assignment(self, coordinator):
        """Test that deterministic assignment is consistent."""
        now = datetime.now(timezone.utc)

        # Add three providers with different health states
        heartbeats = [
            {
                "nodeId": "node-a",
                "instanceId": "instance-1",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "degraded"},
                "capabilities": ["screen.capture@1.0.0"],
                "weights": {"screen.capture@1.0.0": 0.5},
            },
            {
                "nodeId": "node-b",
                "instanceId": "instance-2",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["screen.capture@1.0.0"],
                "weights": {"screen.capture@1.0.0": 1.0},
            },
            {
                "nodeId": "node-c",
                "instanceId": "instance-3",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["screen.capture@1.0.0"],
                "weights": {"screen.capture@1.0.0": 0.8},
            },
        ]

        for hb in heartbeats:
            coordinator.process_heartbeat(hb)

        # Get assignment twice, should be identical
        assignment1 = coordinator.assign_provider("screen.capture@1.0.0")
        assignment2 = coordinator.assign_provider(
            "screen.capture@1.0.0", use_cache=True
        )

        assert assignment1 is not None
        assert assignment2 is not None
        assert assignment1.primary.provider_key() == assignment2.primary.provider_key()
        assert len(assignment1.secondaries) == len(assignment2.secondaries)

        # Primary should be node-b (ok health, highest weight)
        assert "instance-2" in assignment1.primary.provider_key()

    def test_health_based_sorting(self, coordinator):
        """Test that health status affects primary selection."""
        now = datetime.now(timezone.utc)

        # Add providers: one degraded, one ok
        heartbeats = [
            {
                "nodeId": "node-degraded",
                "instanceId": "instance-1",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "degraded"},
                "capabilities": ["test@1.0.0"],
            },
            {
                "nodeId": "node-ok",
                "instanceId": "instance-2",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["test@1.0.0"],
            },
        ]

        for hb in heartbeats:
            coordinator.process_heartbeat(hb)

        assignment = coordinator.assign_provider("test@1.0.0")

        # Primary should be the healthy one
        assert "instance-2" in assignment.primary.provider_key()
        assert assignment.secondaries[0].instance_id == "instance-1"

    def test_failover_primary_down(self, coordinator):
        """Test failover when primary goes down."""
        now = datetime.now(timezone.utc)

        # Add two providers
        heartbeats = [
            {
                "nodeId": "node-primary",
                "instanceId": "instance-1",
                "emittedUtc": now.isoformat(),
                "ttlSec": 10,
                "health": {"status": "ok"},
                "capabilities": ["test@1.0.0"],
            },
            {
                "nodeId": "node-secondary",
                "instanceId": "instance-2",
                "emittedUtc": now.isoformat(),
                "ttlSec": 10,
                "health": {"status": "ok"},
                "capabilities": ["test@1.0.0"],
            },
        ]

        for hb in heartbeats:
            coordinator.process_heartbeat(hb)

        assignment1 = coordinator.assign_provider("test@1.0.0")
        primary_key_1 = assignment1.primary.provider_key()
        primary_instance_1 = assignment1.primary.instance_id

        # Get reference to current primary member for failover
        primary_member_node_id = None
        for member in coordinator._members.values():
            if member.instance_id == primary_instance_1:
                primary_member_node_id = member.node_id
                break

        # Simulate primary going down (mark as expired)
        if primary_member_node_id:
            primary_member = coordinator._members[primary_member_node_id]
            primary_member.last_heartbeat = now - timedelta(seconds=11)

        # Clear cache to force recomputation
        coordinator._assignments.clear()

        assignment2 = coordinator.assign_provider("test@1.0.0")
        primary_key_2 = assignment2.primary.provider_key()
        primary_instance_2 = assignment2.primary.instance_id

        # Primary should have changed to the other provider
        assert primary_key_1 != primary_key_2
        assert primary_instance_1 != primary_instance_2
        # One should be instance-1, the other instance-2
        instances = {primary_instance_1, primary_instance_2}
        assert instances == {"instance-1", "instance-2"}

    def test_multi_capability_coordination(self, coordinator):
        """Test coordination across multiple capabilities."""
        now = datetime.now(timezone.utc)

        # Add providers with different capabilities
        # instance-1 has both cap1 and cap2, with higher weight on cap1
        # instance-2 has only cap1, with default weight
        # instance-3 has only cap2
        heartbeats = [
            {
                "nodeId": "node-a",
                "instanceId": "instance-1",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["cap1@1.0.0", "cap2@1.0.0"],
                "weights": {"cap1@1.0.0": 10, "cap2@1.0.0": 10},  # Higher weight
            },
            {
                "nodeId": "node-b",
                "instanceId": "instance-2",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["cap1@1.0.0"],
            },
            {
                "nodeId": "node-c",
                "instanceId": "instance-3",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["cap2@1.0.0"],
            },
        ]

        for hb in heartbeats:
            coordinator.process_heartbeat(hb)

        # Assign both capabilities
        assign_cap1 = coordinator.assign_provider("cap1@1.0.0")
        assign_cap2 = coordinator.assign_provider("cap2@1.0.0")

        # instance-1 should be primary for both because it has higher weight
        assert assign_cap1.primary.instance_id == "instance-1"  # Higher weight
        assert (
            assign_cap2.primary.instance_id == "instance-1"
        )  # Higher weight and has both

    def test_cache_invalidation(self, coordinator):
        """Test that cache is invalidated when new heartbeat arrives."""
        now = datetime.now(timezone.utc)

        # Add initial provider
        heartbeat1 = {
            "nodeId": "node-a",
            "instanceId": "instance-1",
            "emittedUtc": now.isoformat(),
            "ttlSec": 30,
            "health": {"status": "degraded"},
            "capabilities": ["test@1.0.0"],
        }

        coordinator.process_heartbeat(heartbeat1)
        assignment1 = coordinator.assign_provider("test@1.0.0")

        # Add new provider with better health
        heartbeat2 = {
            "nodeId": "node-b",
            "instanceId": "instance-2",
            "emittedUtc": now.isoformat(),
            "ttlSec": 30,
            "health": {"status": "ok"},
            "capabilities": ["test@1.0.0"],
        }

        coordinator.process_heartbeat(heartbeat2)

        # Get assignment again (should be recomputed since cache was cleared)
        assignment2 = coordinator.assign_provider("test@1.0.0")

        # Primary should have changed
        assert assignment1.primary.instance_id == "instance-1"
        assert assignment2.primary.instance_id == "instance-2"

    def test_clean_expired_members(self, coordinator):
        """Test cleanup of expired members."""
        now = datetime.now(timezone.utc)

        # Add three members with short TTL
        for i in range(3):
            heartbeat = {
                "nodeId": f"node-{i}",
                "instanceId": f"instance-{i}",
                "emittedUtc": now.isoformat(),
                "ttlSec": 5,
                "health": {"status": "ok"},
                "capabilities": ["test@1.0.0"],
            }
            coordinator.process_heartbeat(heartbeat)

        assert len(coordinator._members) == 3

        # Expire first two members
        coordinator._members["node-0"].last_heartbeat = now - timedelta(seconds=6)
        coordinator._members["node-1"].last_heartbeat = now - timedelta(seconds=6)

        # Clean
        removed = coordinator.clean_expired()

        assert removed == 2
        assert len(coordinator._members) == 1
        assert "node-2" in coordinator._members

    def test_provider_ref_contract_roundtrip(self):
        """Test ProviderRef to/from contract conversion."""
        original = ProviderRef(
            hive_id="local",
            instance_id="instance-1",
            component_id="component",
            node_id="node-a",
        )

        contract_data = original.to_dict()
        restored = ProviderRef.from_dict(contract_data)

        assert restored.hive_id == original.hive_id
        assert restored.instance_id == original.instance_id
        assert restored.component_id == original.component_id
        assert restored.node_id == original.node_id

    def test_assignment_contract_roundtrip(self, coordinator):
        """Test ProviderAssignment to/from contract conversion."""
        now = datetime.now(timezone.utc)

        assignment = ProviderAssignment(
            capability_id="test@1.0.0",
            epoch="epoch-1",
            primary=ProviderRef(
                hive_id="local",
                instance_id="instance-1",
                component_id="component",
            ),
            secondaries=[
                ProviderRef(
                    hive_id="local",
                    instance_id="instance-2",
                    component_id="component",
                )
            ],
            computed_utc=now,
        )

        contract_data = assignment.to_contract()
        restored = ProviderAssignment.from_contract(contract_data)

        assert restored.capability_id == assignment.capability_id
        assert restored.epoch == assignment.epoch
        assert restored.primary.provider_key() == assignment.primary.provider_key()
        assert len(restored.secondaries) == len(assignment.secondaries)

    def test_get_stats(self, coordinator):
        """Test statistics reporting."""
        now = datetime.now(timezone.utc)

        heartbeats = [
            {
                "nodeId": "node-a",
                "instanceId": "instance-1",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["cap1@1.0.0"],
            },
            {
                "nodeId": "node-b",
                "instanceId": "instance-2",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["cap2@1.0.0"],
            },
        ]

        for hb in heartbeats:
            coordinator.process_heartbeat(hb)

        coordinator.assign_provider("cap1@1.0.0")
        coordinator.assign_provider("cap2@1.0.0")

        stats = coordinator.get_stats()

        assert stats["totalMembers"] == 2
        assert stats["liveMembers"] == 2
        assert stats["totalCapabilities"] == 2
        assert stats["assignmentsCached"] == 2

    def test_list_members(self, coordinator):
        """Test member listing."""
        now = datetime.now(timezone.utc)

        heartbeat = {
            "nodeId": "node-a",
            "instanceId": "instance-1",
            "emittedUtc": now.isoformat(),
            "ttlSec": 30,
            "health": {"status": "ok"},
            "capabilities": ["test@1.0.0"],
            "labels": {"region": "local"},
        }

        coordinator.process_heartbeat(heartbeat)
        members = coordinator.list_members()

        assert len(members) == 1
        assert members[0]["nodeId"] == "node-a"
        assert members[0]["instanceId"] == "instance-1"
        assert members[0]["health"] == "ok"
        assert members[0]["isLive"] is True
        assert members[0]["labels"] == {"region": "local"}


class TestSwarmIntegration:
    """Integration tests for swarm with other components."""

    def test_concurrent_assignments(self):
        """Test that concurrent assignment requests are handled correctly."""
        coordinator = SwarmMembershipCoordinator("coordinator-1")
        now = datetime.now(timezone.utc)

        # Add providers
        for i in range(5):
            heartbeat = {
                "nodeId": f"node-{i}",
                "instanceId": f"instance-{i}",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["test@1.0.0"],
            }
            coordinator.process_heartbeat(heartbeat)

        # Get multiple assignments
        assignments = [coordinator.assign_provider("test@1.0.0") for _ in range(3)]

        # All should be identical
        primary_key = assignments[0].primary.provider_key()
        for assignment in assignments[1:]:
            assert assignment.primary.provider_key() == primary_key

    def test_weight_based_selection(self):
        """Test that weights influence provider selection."""
        coordinator = SwarmMembershipCoordinator("coordinator-1")
        now = datetime.now(timezone.utc)

        # Add providers with different weights
        heartbeats = [
            {
                "nodeId": "node-low-weight",
                "instanceId": "instance-1",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["test@1.0.0"],
                "weights": {"test@1.0.0": 0.1},
            },
            {
                "nodeId": "node-high-weight",
                "instanceId": "instance-2",
                "emittedUtc": now.isoformat(),
                "ttlSec": 30,
                "health": {"status": "ok"},
                "capabilities": ["test@1.0.0"],
                "weights": {"test@1.0.0": 0.9},
            },
        ]

        for hb in heartbeats:
            coordinator.process_heartbeat(hb)

        assignment = coordinator.assign_provider("test@1.0.0")

        # Should prefer higher weight
        assert "instance-2" in assignment.primary.provider_key()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
