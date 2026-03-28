"""
JetStream-Based Leader Election

Handles:
- Cluster leader election using JetStream KV store
- Leader lease management with automatic renewal
- Automatic failover when leader fails
- Consensus-based decision making
- Leader state tracking
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Callable, List
import threading
import time
import uuid

from .jetstream_integration import JetStreamClient, JetStreamConfig
from .cluster import ClusterMembership, NodeInfo
from .constants import NodeState
from .exceptions import LeaderElectionError


@dataclass
class LeaderLease:
    """Leader lease information"""

    leader_id: str
    acquired_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(
        default_factory=lambda: datetime.utcnow() + timedelta(seconds=30)
    )
    term: int = 1

    def is_expired(self) -> bool:
        """Check if lease is expired"""
        return datetime.utcnow() > self.expires_at

    def remaining_seconds(self) -> float:
        """Get remaining time in seconds"""
        remaining = (self.expires_at - datetime.utcnow()).total_seconds()
        return max(0, remaining)

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "leader_id": self.leader_id,
            "acquired_at": self.acquired_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "term": self.term,
        }


class LeaderCandidate:
    """Candidate for leader position"""

    def __init__(self, node_id: str, node: NodeInfo):
        self.node_id = node_id
        self.node = node
        self.election_priority = 0.5  # Default priority
        self.last_heartbeat = datetime.utcnow()

    def calculate_priority(self) -> float:
        """Calculate election priority based on node state and uptime"""
        # Healthy nodes have higher priority
        if self.node.state == NodeState.HEALTHY:
            return 1.0
        elif self.node.state == NodeState.DEGRADED:
            return 0.5
        else:
            return 0.0


class LeaderElection:
    """Manages cluster leader election"""

    def __init__(
        self, cluster: ClusterMembership, js_client: JetStreamClient, node_id: str
    ):
        self.cluster = cluster
        self.js_client = js_client
        self.node_id = node_id
        self._current_leader: Optional[LeaderLease] = None
        self._is_leader = False
        self._running = False
        self._election_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._listeners: List["LeaderElectionListener"] = []

        # Configuration
        self.lease_duration_seconds = 30
        self.renewal_threshold_seconds = 10  # Renew when < 10 seconds remaining
        self.election_interval_seconds = 5

    async def start(self) -> None:
        """Start leader election"""
        if self._running:
            return

        self._running = True
        await self.js_client.connect()

        # Start election loop in background thread
        self._election_thread = threading.Thread(
            target=self._election_loop, daemon=True
        )
        self._election_thread.start()

    async def stop(self) -> None:
        """Stop leader election"""
        self._running = False
        if self._election_thread:
            self._election_thread.join(timeout=5.0)

        # Release leadership if we're the leader
        if self._is_leader:
            await self._release_leadership()

    def is_leader(self) -> bool:
        """Check if this node is the leader"""
        with self._lock:
            return self._is_leader

    def get_current_leader(self) -> Optional[LeaderLease]:
        """Get current leader information"""
        with self._lock:
            return self._current_leader

    def add_listener(self, listener: "LeaderElectionListener") -> None:
        """Add election listener"""
        self._listeners.append(listener)

    def remove_listener(self, listener: "LeaderElectionListener") -> None:
        """Remove election listener"""
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _election_loop(self) -> None:
        """Main election loop"""
        while self._running:
            try:
                # Try to acquire or renew leadership
                if self._is_leader:
                    self._renew_leadership()
                else:
                    self._attempt_election()

                # Sleep before next election attempt
                time.sleep(self.election_interval_seconds)
            except Exception as e:
                # Log error but continue
                time.sleep(self.election_interval_seconds)

    def _attempt_election(self) -> None:
        """Attempt to become leader"""
        with self._lock:
            try:
                # Check if there's an existing leader
                leader_key = "cluster:leader"
                # Synchronously get current leader from KV store
                import asyncio

                try:
                    loop = asyncio.get_event_loop()
                except RuntimeError:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)

                current_leader_data = loop.run_until_complete(
                    self.js_client.kv_get(leader_key)
                )

                if current_leader_data:
                    current_leader = self._deserialize_leader(current_leader_data)
                    if not current_leader.is_expired():
                        # Current leader still active
                        self._current_leader = current_leader
                        return

                # No active leader, attempt to become leader
                self._become_leader()
            except Exception as e:
                # Failed to acquire leadership
                pass

    def _renew_leadership(self) -> None:
        """Renew leadership lease"""
        with self._lock:
            if not self._current_leader:
                self._is_leader = False
                return

            remaining = self._current_leader.remaining_seconds()

            if remaining > self.renewal_threshold_seconds:
                # No need to renew yet
                return

            # Renew leadership
            try:
                import asyncio

                try:
                    loop = asyncio.get_event_loop()
                except RuntimeError:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)

                new_lease = LeaderLease(
                    leader_id=self.node_id,
                    term=self._current_leader.term + 1,
                )

                loop.run_until_complete(
                    self.js_client.kv_put("cluster:leader", new_lease.to_dict())
                )

                self._current_leader = new_lease
                self._notify_leadership_renewed()
            except Exception:
                self._is_leader = False
                self._current_leader = None
                self._notify_leadership_lost()

    def _become_leader(self) -> None:
        """Become cluster leader"""
        try:
            import asyncio

            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            new_lease = LeaderLease(leader_id=self.node_id, term=1)

            loop.run_until_complete(
                self.js_client.kv_put("cluster:leader", new_lease.to_dict())
            )

            self._is_leader = True
            self._current_leader = new_lease
            self._notify_leadership_acquired()
        except Exception:
            self._is_leader = False
            self._current_leader = None

    async def _release_leadership(self) -> None:
        """Release leadership"""
        with self._lock:
            if self._is_leader:
                try:
                    await self.js_client.kv_delete("cluster:leader")
                except Exception:
                    pass

                self._is_leader = False
                self._current_leader = None
                self._notify_leadership_lost()

    def _deserialize_leader(self, data: dict) -> LeaderLease:
        """Deserialize leader lease from dictionary"""
        return LeaderLease(
            leader_id=data["leader_id"],
            acquired_at=datetime.fromisoformat(data["acquired_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            term=data.get("term", 1),
        )

    def _notify_leadership_acquired(self) -> None:
        """Notify listeners that leadership was acquired"""
        for listener in self._listeners:
            listener.on_leadership_acquired(self.node_id)

    def _notify_leadership_renewed(self) -> None:
        """Notify listeners that leadership was renewed"""
        for listener in self._listeners:
            listener.on_leadership_renewed(self.node_id)

    def _notify_leadership_lost(self) -> None:
        """Notify listeners that leadership was lost"""
        for listener in self._listeners:
            listener.on_leadership_lost(self.node_id)


class LeaderElectionListener:
    """Listener for leader election events"""

    def on_leadership_acquired(self, leader_id: str) -> None:
        """Called when node acquires leadership"""
        pass

    def on_leadership_renewed(self, leader_id: str) -> None:
        """Called when leadership is renewed"""
        pass

    def on_leadership_lost(self, leader_id: str) -> None:
        """Called when leadership is lost"""
        pass
