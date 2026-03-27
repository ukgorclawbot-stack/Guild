"""Multi-coordinator consensus for distributed mesh reconciliation.

Enables multiple mesh coordinators to reach consensus on capability views via:
- Event-based gossip protocol (eventual consistency)
- NATS event bus for cross-hive communication
- Version clocks for ordering detection
- Conflict resolution (last-write-wins, voting)
- State reconciliation and catch-up
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set
from uuid import uuid4

from loguru import logger


class ConflictResolution(Enum):
    """Conflict resolution strategies."""

    LAST_WRITE_WINS = "last_write_wins"
    VOTING = "voting"
    LOCAL_PREFERENCE = "local_preference"
    REMOTE_PREFERENCE = "remote_preference"


@dataclass
class VectorClock:
    """Vector clock for causal ordering of events.

    Maps coordinator_id -> timestamp for event ordering.
    """

    clock: Dict[str, int] = field(default_factory=dict)

    def increment(self, coordinator_id: str) -> None:
        """Increment clock for coordinator."""
        self.clock[coordinator_id] = self.clock.get(coordinator_id, 0) + 1

    def merge(self, other: VectorClock) -> None:
        """Merge with another clock (take maximum for each coordinator)."""
        for cid, ts in other.clock.items():
            self.clock[cid] = max(self.clock.get(cid, 0), ts)

    def happens_before(self, other: VectorClock) -> bool:
        """Check if this clock happens before other."""
        at_least_once = False
        for cid in set(self.clock.keys()) | set(other.clock.keys()):
            self_ts = self.clock.get(cid, 0)
            other_ts = other.clock.get(cid, 0)

            if self_ts > other_ts:
                return False
            if self_ts < other_ts:
                at_least_once = True

        return at_least_once

    def concurrent_with(self, other: VectorClock) -> bool:
        """Check if clocks are concurrent (neither happens before)."""
        return not self.happens_before(other) and not other.happens_before(self)

    def to_dict(self) -> Dict[str, int]:
        """Convert to dictionary."""
        return self.clock.copy()

    @staticmethod
    def from_dict(data: Dict[str, int]) -> VectorClock:
        """Create from dictionary."""
        clock = VectorClock()
        clock.clock = data.copy()
        return clock


@dataclass
class MeshAdvertisementEvent:
    """Mesh advertisement event for consensus protocol.

    Attributes:
        event_id: Unique event identifier.
        coordinator_id: ID of originating coordinator.
        event_type: 'advertise', 'revoke', 'update', 'reconcile'.
        capability_id: Capability being advertised.
        provider_key: Provider key.
        payload: Full advertisement payload.
        vector_clock: Causal ordering clock.
        timestamp: Wall-clock timestamp.
        ack_count: Number of acknowledgments received.
        checksum: Optional content hash for integrity.
    """

    event_id: str
    coordinator_id: str
    event_type: str  # advertise, revoke, update, reconcile
    capability_id: str
    provider_key: str
    payload: Dict[str, Any]
    vector_clock: VectorClock
    timestamp: float = field(default_factory=time.time)
    ack_count: int = 0
    checksum: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "eventId": self.event_id,
            "coordinatorId": self.coordinator_id,
            "eventType": self.event_type,
            "capabilityId": self.capability_id,
            "providerKey": self.provider_key,
            "payload": self.payload,
            "vectorClock": self.vector_clock.to_dict(),
            "timestamp": self.timestamp,
            "ackCount": self.ack_count,
            "checksum": self.checksum,
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> MeshAdvertisementEvent:
        """Create from dictionary."""
        return MeshAdvertisementEvent(
            event_id=data["eventId"],
            coordinator_id=data["coordinatorId"],
            event_type=data["eventType"],
            capability_id=data["capabilityId"],
            provider_key=data["providerKey"],
            payload=data["payload"],
            vector_clock=VectorClock.from_dict(data["vectorClock"]),
            timestamp=data.get("timestamp", time.time()),
            ack_count=data.get("ackCount", 0),
            checksum=data.get("checksum"),
        )


@dataclass
class ConsensusState:
    """Current consensus state for a provider."""

    provider_key: str
    capabilities: Dict[str, Any] = field(default_factory=dict)  # capability_id -> event
    last_event_id: Optional[str] = None
    last_update_time: float = field(default_factory=time.time)
    agreement_count: int = 0  # Number of coordinators agreeing
    disputed: bool = False  # If conflicting views exist


class MultiCoordinatorConsensus:
    """Distributed mesh consensus manager.

    Coordinates multiple mesh directory instances to maintain
    consistent views across a federation.
    """

    def __init__(
        self,
        coordinator_id: str,
        event_callback: Optional[Callable[[MeshAdvertisementEvent], Any]] = None,
    ) -> None:
        """Initialize consensus manager.

        Args:
            coordinator_id: Unique ID for this coordinator.
            event_callback: Optional callback for received events.
        """
        self.coordinator_id = coordinator_id
        self.event_callback = event_callback

        # Local state
        self.vector_clock = VectorClock()
        self.vector_clock.increment(coordinator_id)

        # Event log for ordering
        self.event_log: Dict[str, MeshAdvertisementEvent] = {}
        self.event_order: List[str] = []  # Ordered event IDs

        # Consensus state per provider
        self.consensus_state: Dict[str, ConsensusState] = {}

        # Pending acknowledgments
        self.pending_acks: Dict[
            str, Set[str]
        ] = {}  # event_id -> set of coordinator_ids

        # Coordinator registry
        self.known_coordinators: Set[str] = {coordinator_id}

        # Last seen version per coordinator
        self.coordinator_versions: Dict[str, VectorClock] = {
            coordinator_id: VectorClock()
        }

        logger.info(f"MultiCoordinatorConsensus initialized for {coordinator_id}")

    def publish_advertisement(
        self,
        capability_id: str,
        provider_key: str,
        payload: Dict[str, Any],
    ) -> MeshAdvertisementEvent:
        """Publish advertisement to consensus protocol.

        Args:
            capability_id: Capability ID.
            provider_key: Provider key.
            payload: Advertisement payload.

        Returns:
            MeshAdvertisementEvent that was published.
        """
        self.vector_clock.increment(self.coordinator_id)

        event = MeshAdvertisementEvent(
            event_id=str(uuid4()),
            coordinator_id=self.coordinator_id,
            event_type="advertise",
            capability_id=capability_id,
            provider_key=provider_key,
            payload=payload,
            vector_clock=VectorClock.from_dict(self.vector_clock.to_dict()),
        )

        # Add to log
        self._add_event(event)

        logger.debug(f"Published advertisement event {event.event_id}")
        return event

    def receive_event(self, event: MeshAdvertisementEvent) -> bool:
        """Receive and process event from remote coordinator.

        Args:
            event: Event from remote coordinator.

        Returns:
            True if event was accepted, False if rejected/duplicate.
        """
        # Check if duplicate
        if event.event_id in self.event_log:
            logger.debug(f"Received duplicate event {event.event_id}")
            return False

        # Update known coordinators
        if event.coordinator_id not in self.known_coordinators:
            self.known_coordinators.add(event.coordinator_id)
            self.coordinator_versions[event.coordinator_id] = VectorClock()

        # Merge vector clocks
        self.vector_clock.merge(event.vector_clock)
        self.vector_clock.increment(self.coordinator_id)

        # Add to log
        self._add_event(event)

        # Invoke callback if provided
        if self.event_callback:
            try:
                self.event_callback(event)
            except Exception as e:
                logger.error(f"Error in event callback: {e}")

        logger.debug(f"Received event {event.event_id} from {event.coordinator_id}")
        return True

    def acknowledge_event(self, event_id: str, coordinator_id: str) -> int:
        """Record acknowledgment for event from coordinator.

        Args:
            event_id: Event to acknowledge.
            coordinator_id: Coordinator acknowledging.

        Returns:
            Total acknowledgments received.
        """
        if event_id not in self.pending_acks:
            self.pending_acks[event_id] = set()

        self.pending_acks[event_id].add(coordinator_id)

        # Update event's ack count
        if event_id in self.event_log:
            self.event_log[event_id].ack_count = len(self.pending_acks[event_id])

        return len(self.pending_acks[event_id])

    def get_consensus_view(self, provider_key: str) -> Optional[Dict[str, Any]]:
        """Get consensus view for provider.

        Args:
            provider_key: Provider to query.

        Returns:
            Consensus state or None if unknown.
        """
        return (
            self.consensus_state.get(provider_key).__dict__
            if provider_key in self.consensus_state
            else None
        )

    def resolve_conflict(
        self,
        provider_key: str,
        local_event: MeshAdvertisementEvent,
        remote_event: MeshAdvertisementEvent,
        strategy: ConflictResolution = ConflictResolution.LAST_WRITE_WINS,
    ) -> MeshAdvertisementEvent:
        """Resolve conflicting events using specified strategy.

        Args:
            provider_key: Provider with conflict.
            local_event: Event from local coordinator.
            remote_event: Event from remote coordinator.
            strategy: Conflict resolution strategy.

        Returns:
            Winning event.
        """
        if strategy == ConflictResolution.LAST_WRITE_WINS:
            # Use wall-clock timestamp
            winner = (
                local_event
                if local_event.timestamp > remote_event.timestamp
                else remote_event
            )

        elif strategy == ConflictResolution.VOTING:
            # Get agreement counts (simplified - would need actual voting)
            local_acks = self.pending_acks.get(local_event.event_id, set())
            remote_acks = self.pending_acks.get(remote_event.event_id, set())
            winner = (
                local_event if len(local_acks) >= len(remote_acks) else remote_event
            )

        elif strategy == ConflictResolution.LOCAL_PREFERENCE:
            winner = local_event

        elif strategy == ConflictResolution.REMOTE_PREFERENCE:
            winner = remote_event

        else:
            winner = local_event  # Default

        logger.info(
            f"Resolved conflict for {provider_key}: chose {winner.coordinator_id} "
            f"(strategy={strategy.value})"
        )

        # Mark state as not disputed
        if provider_key in self.consensus_state:
            self.consensus_state[provider_key].disputed = False

        return winner

    def request_reconciliation(self, remote_coordinator_id: str) -> Dict[str, Any]:
        """Request state reconciliation from remote coordinator.

        Args:
            remote_coordinator_id: Coordinator to sync with.

        Returns:
            Reconciliation request payload.
        """
        return {
            "eventType": "reconcile",
            "coordinatorId": self.coordinator_id,
            "vectorClock": self.vector_clock.to_dict(),
            "lastSeenVersion": self.coordinator_versions.get(
                remote_coordinator_id, VectorClock()
            ).to_dict(),
            "eventCount": len(self.event_log),
            "timestamp": time.time(),
        }

    def apply_reconciliation(
        self,
        remote_coordinator_id: str,
        remote_events: List[Dict[str, Any]],
    ) -> int:
        """Apply events from remote coordinator during reconciliation.

        Args:
            remote_coordinator_id: Coordinator being synced.
            remote_events: Events from remote coordinator.

        Returns:
            Number of new events applied.
        """
        count = 0

        for event_data in remote_events:
            try:
                event = MeshAdvertisementEvent.from_dict(event_data)

                # Skip if already have
                if event.event_id in self.event_log:
                    continue

                # Accept if remote coordinator's clock is ahead
                remote_clock = event.vector_clock
                local_version = self.coordinator_versions.get(
                    remote_coordinator_id, VectorClock()
                )

                if remote_clock.happens_before(local_version):
                    continue  # Already processed

                # Accept event
                if self.receive_event(event):
                    count += 1
            except Exception as e:
                logger.error(f"Error applying reconciliation event: {e}")

        # Update coordinator version
        if remote_events:
            last_event = MeshAdvertisementEvent.from_dict(remote_events[-1])
            self.coordinator_versions[remote_coordinator_id] = VectorClock.from_dict(
                last_event.vector_clock.to_dict()
            )

        logger.debug(
            f"Applied {count} events from reconciliation with {remote_coordinator_id}"
        )
        return count

    def get_event_log(
        self, since_event_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get event log for transmission to remote.

        Args:
            since_event_id: Only events after this ID (optional).

        Returns:
            List of events as dictionaries.
        """
        if since_event_id and since_event_id in self.event_order:
            idx = self.event_order.index(since_event_id)
            event_ids = self.event_order[idx + 1 :]
        else:
            event_ids = self.event_order

        return [self.event_log[eid].to_dict() for eid in event_ids]

    def get_stats(self) -> Dict[str, Any]:
        """Get consensus statistics.

        Returns:
            Statistics dictionary.
        """
        disputed_providers = sum(
            1 for state in self.consensus_state.values() if state.disputed
        )

        total_acks = sum(len(acks) for acks in self.pending_acks.values())

        return {
            "coordinator_id": self.coordinator_id,
            "known_coordinators": len(self.known_coordinators),
            "event_log_size": len(self.event_log),
            "consensus_states": len(self.consensus_state),
            "disputed_providers": disputed_providers,
            "pending_acks": len(self.pending_acks),
            "total_acknowledgments": total_acks,
            "vector_clock": self.vector_clock.to_dict(),
        }

    def _add_event(self, event: MeshAdvertisementEvent) -> None:
        """Add event to log and update consensus state.

        Args:
            event: Event to add.
        """
        self.event_log[event.event_id] = event
        self.event_order.append(event.event_id)

        # Update consensus state for provider
        provider_key = event.provider_key
        if provider_key not in self.consensus_state:
            self.consensus_state[provider_key] = ConsensusState(
                provider_key=provider_key
            )

        state = self.consensus_state[provider_key]

        # Update capability in consensus view
        if event.event_type == "advertise":
            state.capabilities[event.capability_id] = event
            state.last_event_id = event.event_id
            state.last_update_time = event.timestamp

        elif event.event_type == "revoke":
            state.capabilities.pop(event.capability_id, None)
            state.last_event_id = event.event_id
            state.last_update_time = event.timestamp


class ConsensusGossipProtocol:
    """Gossip protocol for mesh consensus propagation.

    Implements eventual consistency via periodic gossip.
    """

    def __init__(
        self,
        consensus: MultiCoordinatorConsensus,
        peer_broadcasters: Dict[str, Callable[[Dict[str, Any]], Any]] = None,
    ) -> None:
        """Initialize gossip protocol.

        Args:
            consensus: MultiCoordinatorConsensus instance.
            peer_broadcasters: Map of coordinator_id -> broadcast function.
        """
        self.consensus = consensus
        self.peer_broadcasters = peer_broadcasters or {}
        self.last_gossiped_event_id: Optional[str] = None

        logger.info("ConsensusGossipProtocol initialized")

    def register_broadcaster(
        self,
        coordinator_id: str,
        broadcaster: Callable[[Dict[str, Any]], Any],
    ) -> None:
        """Register broadcaster for remote coordinator.

        Args:
            coordinator_id: Remote coordinator ID.
            broadcaster: Callable to send gossip message.
        """
        self.peer_broadcasters[coordinator_id] = broadcaster
        logger.debug(f"Registered broadcaster for {coordinator_id}")

    async def gossip_round(self) -> int:
        """Execute one round of gossip to all peers.

        Returns:
            Number of messages sent.
        """
        # Get new events since last gossip
        events = self.consensus.get_event_log(self.last_gossiped_event_id)

        if not events:
            return 0

        message = {
            "coordinatorId": self.consensus.coordinator_id,
            "vectorClock": self.consensus.vector_clock.to_dict(),
            "events": events,
            "timestamp": time.time(),
        }

        count = 0
        for peer_id, broadcaster in self.peer_broadcasters.items():
            try:
                broadcaster(message)
                count += 1
            except Exception as e:
                logger.error(f"Error gossiping to {peer_id}: {e}")

        # Update last gossiped
        if events:
            self.last_gossiped_event_id = events[-1]["eventId"]

        logger.debug(f"Gossip round sent {count} messages with {len(events)} events")
        return count

    async def periodic_gossip(self, interval: float = 5.0) -> None:
        """Run periodic gossip loop.

        Args:
            interval: Seconds between gossip rounds.
        """
        import asyncio

        while True:
            try:
                await asyncio.sleep(interval)
                await self.gossip_round()
            except asyncio.CancelledError:
                logger.info("Periodic gossip cancelled")
                break
            except Exception as e:
                logger.error(f"Error in gossip loop: {e}")
