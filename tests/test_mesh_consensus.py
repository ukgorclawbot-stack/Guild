"""Tests for multi-coordinator consensus.

Coverage:
- VectorClock: Causal ordering
- MeshAdvertisementEvent: Event handling
- MultiCoordinatorConsensus: Consensus protocol
- ConsensusGossipProtocol: Gossip propagation
"""

import pytest
from datetime import datetime

from core.mesh_consensus import (
    VectorClock,
    MeshAdvertisementEvent,
    MultiCoordinatorConsensus,
    ConsensusGossipProtocol,
    ConflictResolution,
)


class TestVectorClock:
    """Test vector clock implementation."""

    def test_initialization(self):
        """Test clock initialization."""
        clock = VectorClock()
        assert clock.clock == {}

    def test_increment(self):
        """Test incrementing coordinator."""
        clock = VectorClock()
        clock.increment("coordinator1")
        assert clock.clock["coordinator1"] == 1

        clock.increment("coordinator1")
        assert clock.clock["coordinator1"] == 2

    def test_merge(self):
        """Test merging clocks."""
        clock1 = VectorClock()
        clock1.clock = {"coord1": 3, "coord2": 1}

        clock2 = VectorClock()
        clock2.clock = {"coord1": 2, "coord3": 5}

        clock1.merge(clock2)

        assert clock1.clock["coord1"] == 3  # Max of 3 and 2
        assert clock1.clock["coord2"] == 1  # From clock1
        assert clock1.clock["coord3"] == 5  # From clock2

    def test_happens_before(self):
        """Test happens-before relationship."""
        clock1 = VectorClock()
        clock1.clock = {"coord1": 1, "coord2": 1}

        clock2 = VectorClock()
        clock2.clock = {"coord1": 2, "coord2": 1}

        # clock1 happens before clock2
        assert clock1.happens_before(clock2)
        assert not clock2.happens_before(clock1)

    def test_concurrent(self):
        """Test concurrent clocks."""
        clock1 = VectorClock()
        clock1.clock = {"coord1": 2, "coord2": 1}

        clock2 = VectorClock()
        clock2.clock = {"coord1": 1, "coord2": 2}

        # Clocks are concurrent (neither happens before)
        assert clock1.concurrent_with(clock2)
        assert clock2.concurrent_with(clock1)

    def test_serialization(self):
        """Test clock serialization."""
        clock = VectorClock()
        clock.clock = {"coord1": 5, "coord2": 3}

        data = clock.to_dict()
        restored = VectorClock.from_dict(data)

        assert restored.clock == clock.clock


class TestMeshAdvertisementEvent:
    """Test mesh advertisement events."""

    def test_event_creation(self):
        """Test creating event."""
        clock = VectorClock()
        clock.increment("coord1")

        event = MeshAdvertisementEvent(
            event_id="evt1",
            coordinator_id="coord1",
            event_type="advertise",
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
            vector_clock=clock,
        )

        assert event.event_id == "evt1"
        assert event.event_type == "advertise"

    def test_event_serialization(self):
        """Test event serialization."""
        clock = VectorClock()
        clock.clock = {"coord1": 1}

        event = MeshAdvertisementEvent(
            event_id="evt1",
            coordinator_id="coord1",
            event_type="advertise",
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
            vector_clock=clock,
        )

        data = event.to_dict()
        restored = MeshAdvertisementEvent.from_dict(data)

        assert restored.event_id == event.event_id
        assert restored.coordinator_id == event.coordinator_id
        assert restored.capability_id == event.capability_id


class TestMultiCoordinatorConsensus:
    """Test consensus manager."""

    def test_initialization(self):
        """Test consensus initialization."""
        consensus = MultiCoordinatorConsensus("coord1")
        assert consensus.coordinator_id == "coord1"
        assert "coord1" in consensus.known_coordinators

    def test_publish_advertisement(self):
        """Test publishing advertisement."""
        consensus = MultiCoordinatorConsensus("coord1")

        event = consensus.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
        )

        assert event.event_id in consensus.event_log
        assert event.coordinator_id == "coord1"
        assert event.event_type == "advertise"

    def test_receive_event(self):
        """Test receiving remote event."""
        consensus1 = MultiCoordinatorConsensus("coord1")
        consensus2 = MultiCoordinatorConsensus("coord2")

        # Publish from coord2
        event = consensus2.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
        )

        # Receive at coord1
        accepted = consensus1.receive_event(event)
        assert accepted
        assert event.event_id in consensus1.event_log
        assert "coord2" in consensus1.known_coordinators

    def test_duplicate_event_rejected(self):
        """Test that duplicate events are rejected."""
        consensus = MultiCoordinatorConsensus("coord1")

        event = consensus.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
        )

        # Try to receive same event
        accepted = consensus.receive_event(event)
        assert not accepted

    def test_acknowledge_event(self):
        """Test event acknowledgment."""
        consensus = MultiCoordinatorConsensus("coord1")

        event = consensus.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
        )

        # Acknowledge from remote coordinators
        count1 = consensus.acknowledge_event(event.event_id, "coord2")
        count2 = consensus.acknowledge_event(event.event_id, "coord3")

        assert count1 == 1
        assert count2 == 2
        assert event.ack_count == 2

    def test_consensus_view(self):
        """Test getting consensus view."""
        consensus = MultiCoordinatorConsensus("coord1")

        consensus.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
        )

        view = consensus.get_consensus_view("hive/inst/comp")
        assert view is not None
        assert "cap1" in view["capabilities"]

    def test_resolve_last_write_wins(self):
        """Test last-write-wins conflict resolution."""
        consensus = MultiCoordinatorConsensus("coord1")

        # Create two conflicting events with different timestamps
        clock = VectorClock()
        clock.increment("coord1")

        event1 = MeshAdvertisementEvent(
            event_id="evt1",
            coordinator_id="coord1",
            event_type="advertise",
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"version": 1},
            vector_clock=clock,
            timestamp=100.0,
        )

        event2 = MeshAdvertisementEvent(
            event_id="evt2",
            coordinator_id="coord2",
            event_type="advertise",
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"version": 2},
            vector_clock=clock,
            timestamp=200.0,
        )

        winner = consensus.resolve_conflict(
            "hive/inst/comp",
            event1,
            event2,
            ConflictResolution.LAST_WRITE_WINS,
        )

        # event2 has later timestamp
        assert winner.event_id == "evt2"

    def test_resolve_local_preference(self):
        """Test local preference conflict resolution."""
        consensus = MultiCoordinatorConsensus("coord1")

        clock = VectorClock()
        event1 = MeshAdvertisementEvent(
            event_id="evt1",
            coordinator_id="coord1",
            event_type="advertise",
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"version": 1},
            vector_clock=clock,
        )

        event2 = MeshAdvertisementEvent(
            event_id="evt2",
            coordinator_id="coord2",
            event_type="advertise",
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"version": 2},
            vector_clock=clock,
        )

        winner = consensus.resolve_conflict(
            "hive/inst/comp",
            event1,
            event2,
            ConflictResolution.LOCAL_PREFERENCE,
        )

        # Local event wins
        assert winner.event_id == "evt1"

    def test_request_reconciliation(self):
        """Test reconciliation request."""
        consensus = MultiCoordinatorConsensus("coord1")

        request = consensus.request_reconciliation("coord2")

        assert request["coordinatorId"] == "coord1"
        assert "vectorClock" in request
        assert "lastSeenVersion" in request

    def test_apply_reconciliation(self):
        """Test applying reconciliation events."""
        consensus1 = MultiCoordinatorConsensus("coord1")
        consensus2 = MultiCoordinatorConsensus("coord2")

        # Generate events on coord2
        event1 = consensus2.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data1"},
        )

        event2 = consensus2.publish_advertisement(
            capability_id="cap2",
            provider_key="hive/inst/comp",
            payload={"test": "data2"},
        )

        # Get events for reconciliation
        events = consensus2.get_event_log()

        # Apply to coord1
        count = consensus1.apply_reconciliation("coord2", events)

        assert count == 2
        assert event1.event_id in consensus1.event_log
        assert event2.event_id in consensus1.event_log

    def test_get_stats(self):
        """Test getting consensus statistics."""
        consensus = MultiCoordinatorConsensus("coord1")

        consensus.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
        )

        stats = consensus.get_stats()

        assert stats["coordinator_id"] == "coord1"
        assert stats["event_log_size"] == 1
        assert stats["consensus_states"] == 1
        assert stats["known_coordinators"] == 1


class TestConsensusGossipProtocol:
    """Test gossip protocol."""

    def test_gossip_initialization(self):
        """Test gossip protocol initialization."""
        consensus = MultiCoordinatorConsensus("coord1")
        gossip = ConsensusGossipProtocol(consensus)

        assert gossip.consensus == consensus
        assert len(gossip.peer_broadcasters) == 0

    def test_register_broadcaster(self):
        """Test registering broadcaster."""
        consensus = MultiCoordinatorConsensus("coord1")
        gossip = ConsensusGossipProtocol(consensus)

        def broadcaster(msg):
            pass

        gossip.register_broadcaster("coord2", broadcaster)
        assert "coord2" in gossip.peer_broadcasters

    @pytest.mark.asyncio
    async def test_gossip_round(self):
        """Test gossip round."""
        consensus = MultiCoordinatorConsensus("coord1")

        consensus.publish_advertisement(
            capability_id="cap1",
            provider_key="hive/inst/comp",
            payload={"test": "data"},
        )

        gossip = ConsensusGossipProtocol(consensus)

        messages_sent = []

        def broadcaster(msg):
            messages_sent.append(msg)

        gossip.register_broadcaster("coord2", broadcaster)

        count = await gossip.gossip_round()

        assert count == 1
        assert len(messages_sent) == 1
        assert messages_sent[0]["coordinatorId"] == "coord1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
