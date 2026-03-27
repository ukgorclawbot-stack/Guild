"""
Phase 5 Swarm Membership Coordinator

Implements deterministic provider assignment with TTL-based liveness.
Answers: "Who is primary for capability X right now?"

Key Features:
- Membership heartbeat tracking with TTL expiry
- Deterministic primary selection (health > weight > last_seen > lexicographic)
- Provider assignment with epoch tracking
- Fallback to mesh/local providers when swarm unavailable
- Multi-region/multi-hive support

Design Notes:
- Does NOT provide delivery guarantees (Hive owns outbox/ack/replay)
- Does NOT require consensus (single coordinator sufficient for MVP)
- Contracts: swarm-membership-heartbeat.v1, swarm-provider-assignment.v1
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from loguru import logger


class HealthStatus(str, Enum):
    """Health states from swarm-membership-heartbeat schema."""

    OK = "ok"
    DEGRADED = "degraded"
    DOWN = "down"


@dataclass
class ProviderRef:
    """Provider reference (from swarm-provider-assignment schema)."""

    hive_id: str
    instance_id: str
    component_id: str
    node_id: Optional[str] = None

    def provider_key(self) -> str:
        """Deterministic provider key for sorting."""
        return f"{self.hive_id}/{self.instance_id}/{self.component_id}"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to contract format."""
        data = {
            "hiveId": self.hive_id,
            "instanceId": self.instance_id,
            "componentId": self.component_id,
        }
        if self.node_id:
            data["nodeId"] = self.node_id
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ProviderRef:
        """Create from contract data."""
        return cls(
            hive_id=data["hiveId"],
            instance_id=data["instanceId"],
            component_id=data["componentId"],
            node_id=data.get("nodeId"),
        )


@dataclass
class CoordinatorRef:
    """Coordinator reference (from swarm-provider-assignment schema)."""

    node_id: str
    instance_id: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert to contract format."""
        return {
            "nodeId": self.node_id,
            "instanceId": self.instance_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> CoordinatorRef:
        """Create from contract data."""
        return cls(
            node_id=data["nodeId"],
            instance_id=data["instanceId"],
        )


@dataclass
class MemberState:
    """Internal member state (not exported to contract)."""

    node_id: str
    instance_id: str
    health_status: HealthStatus
    capabilities: Set[str]
    weights: Dict[str, float]  # Per-capability weights
    last_heartbeat: datetime
    ttl_sec: int
    labels: Dict[str, str]

    def is_live(self, now: datetime) -> bool:
        """Check if member is still live based on TTL."""
        age_sec = (now - self.last_heartbeat).total_seconds()
        return age_sec <= self.ttl_sec

    def health_rank(self) -> int:
        """Numeric rank for sorting (lower is better)."""
        if self.health_status == HealthStatus.OK:
            return 0
        elif self.health_status == HealthStatus.DEGRADED:
            return 1
        else:  # DOWN
            return 2
        return 99

    def to_provider_ref(self, capability_id: str) -> ProviderRef:
        """Convert to provider reference for assignment."""
        # Extract component_id from node_id or use default
        # Convention: node_id might be "hive-local/component-name" or just "node-1"
        component_id = (
            self.node_id.split("/")[-1] if "/" in self.node_id else self.node_id
        )
        return ProviderRef(
            hive_id="local",  # Default; can be overridden in extensions
            instance_id=self.instance_id,
            component_id=component_id,
            node_id=self.node_id,
        )


@dataclass
class ProviderAssignment:
    """Swarm provider assignment result."""

    capability_id: str
    epoch: str
    primary: ProviderRef
    secondaries: List[ProviderRef] = field(default_factory=list)
    computed_utc: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    coordinator: Optional[CoordinatorRef] = None
    reason: str = "deterministic selection"

    def to_contract(self) -> Dict[str, Any]:
        """Convert to swarm-provider-assignment contract."""
        data = {
            "schemaName": "SwarmProviderAssignment",
            "schemaVersion": "1.0.0",
            "computedUtc": self.computed_utc.isoformat(),
            "epoch": self.epoch,
            "capabilityId": self.capability_id,
            "primary": self.primary.to_dict(),
        }
        if self.secondaries:
            data["secondaries"] = [s.to_dict() for s in self.secondaries]
        if self.coordinator:
            data["coordinator"] = self.coordinator.to_dict()
        if self.reason:
            data["reason"] = self.reason
        return data

    @classmethod
    def from_contract(cls, data: Dict[str, Any]) -> ProviderAssignment:
        """Create from contract data."""
        return cls(
            capability_id=data["capabilityId"],
            epoch=data["epoch"],
            primary=ProviderRef.from_dict(data["primary"]),
            secondaries=[ProviderRef.from_dict(s) for s in data.get("secondaries", [])],
            computed_utc=datetime.fromisoformat(data["computedUtc"]),
            coordinator=(
                CoordinatorRef.from_dict(data["coordinator"])
                if data.get("coordinator")
                else None
            ),
            reason=data.get("reason", ""),
        )


class SwarmMembershipCoordinator:
    """
    Phase 5 Swarm Membership Coordinator

    Maintains liveness state and computes deterministic provider assignments.
    """

    def __init__(
        self,
        node_id: str,
        instance_id: Optional[str] = None,
        default_secondaries_count: int = 2,
    ):
        """
        Initialize coordinator.

        Args:
            node_id: Stable identity of coordinator node
            instance_id: Process/run identity (auto-generated if not provided)
            default_secondaries_count: Number of secondary providers to include
        """
        self.node_id = node_id
        self.instance_id = instance_id or str(uuid.uuid4())[:8]
        self.default_secondaries_count = default_secondaries_count

        # Liveness table: node_id -> MemberState
        self._members: Dict[str, MemberState] = {}

        # Assignment cache: capability_id -> ProviderAssignment
        self._assignments: Dict[str, ProviderAssignment] = {}

        # Epoch counter for ordering assignments
        self._epoch_counter = 0

        logger.debug(
            f"SwarmMembershipCoordinator initialized: {self.node_id}/{self.instance_id}"
        )

    def process_heartbeat(self, heartbeat: Dict[str, Any]) -> MemberState:
        """
        Process a membership heartbeat.

        Heartbeat format (from contract):
        {
            "schemaName": "SwarmMembershipHeartbeat",
            "schemaVersion": "1.0.0",
            "emittedUtc": "2026-02-06T12:00:00Z",
            "ttlSec": 30,
            "nodeId": "node-a",
            "instanceId": "dev-01",
            "health": {"status": "ok"},
            "capabilities": ["capability@1.0.0", ...],
            "labels": {...},
            "weights": {...}
        }

        Args:
            heartbeat: Heartbeat data from contract

        Returns:
            Updated MemberState
        """
        node_id = heartbeat["nodeId"]
        instance_id = heartbeat["instanceId"]
        ttl_sec = heartbeat["ttlSec"]
        health_status = HealthStatus(heartbeat["health"]["status"])
        capabilities = set(heartbeat.get("capabilities", []))
        labels = heartbeat.get("labels", {})
        weights = heartbeat.get("weights", {})

        now = datetime.now(timezone.utc)
        member = self._members.get(node_id)

        if member is None:
            member = MemberState(
                node_id=node_id,
                instance_id=instance_id,
                health_status=health_status,
                capabilities=capabilities,
                weights=weights,
                last_heartbeat=now,
                ttl_sec=ttl_sec,
                labels=labels,
            )
            self._members[node_id] = member
            logger.info(f"Registered new member: {node_id}/{instance_id}")
        else:
            member.instance_id = instance_id
            member.health_status = health_status
            member.capabilities = capabilities
            member.weights = weights
            member.last_heartbeat = now
            member.ttl_sec = ttl_sec
            member.labels = labels
            logger.debug(f"Updated member: {node_id}/{instance_id}")

        # Trigger re-assignment for affected capabilities
        self._recompute_assignments(capabilities)

        return member

    def _recompute_assignments(self, affected_capabilities: Set[str]) -> None:
        """Recompute assignments for capabilities that may have changed."""
        for cap_id in affected_capabilities:
            # Force recomputation on next query
            self._assignments.pop(cap_id, None)

    def get_live_members(self) -> Dict[str, MemberState]:
        """Get all members that are currently live."""
        now = datetime.now(timezone.utc)
        return {
            node_id: member
            for node_id, member in self._members.items()
            if member.is_live(now)
        }

    def get_providers_for_capability(self, capability_id: str) -> List[MemberState]:
        """
        Get all live providers for a capability, sorted by health.

        Returns list in deterministic order:
        1. Health (ok > degraded > down)
        2. Weight for this capability (higher is better, default 0)
        3. Last seen (most recent first)
        4. Provider key (lexicographic)
        """
        now = datetime.now(timezone.utc)
        providers = []

        for member in self._members.values():
            if not member.is_live(now):
                continue
            if capability_id not in member.capabilities:
                continue
            providers.append(member)

        # Deterministic sort
        providers.sort(
            key=lambda m: (
                m.health_rank(),  # Health: lower rank is better
                -m.weights.get(capability_id, 0.0),  # Weight: higher is better
                -m.last_heartbeat.timestamp(),  # Last seen: more recent is better
                m.to_provider_ref(capability_id).provider_key(),  # Lexicographic
            )
        )

        return providers

    def assign_provider(
        self,
        capability_id: str,
        use_cache: bool = True,
    ) -> Optional[ProviderAssignment]:
        """
        Get or compute provider assignment for capability.

        Uses cached assignment if available and use_cache=True.
        Otherwise recomputes deterministically.

        Args:
            capability_id: Capability to assign provider for
            use_cache: Whether to return cached assignment if valid

        Returns:
            ProviderAssignment with primary and secondaries, or None if no providers
        """
        # Check cache
        if use_cache:
            cached = self._assignments.get(capability_id)
            if cached is not None:
                # Verify primary is still live
                primary_node = None
                for member in self._members.values():
                    if (
                        member.instance_id == cached.primary.instance_id
                        and member.node_id in (cached.primary.node_id, "")
                    ):
                        primary_node = member
                        break

                if primary_node and primary_node.is_live(datetime.now(timezone.utc)):
                    logger.debug(
                        f"Using cached assignment for {capability_id}: {cached.primary.provider_key()}"
                    )
                    return cached

        # Recompute
        providers = self.get_providers_for_capability(capability_id)
        if not providers:
            logger.warning(f"No live providers for capability: {capability_id}")
            return None

        # Create assignment
        self._epoch_counter += 1
        epoch = f"epoch-{self._epoch_counter}"

        primary_ref = providers[0].to_provider_ref(capability_id)
        secondaries = [
            p.to_provider_ref(capability_id)
            for p in providers[1 : 1 + self.default_secondaries_count]
        ]

        assignment = ProviderAssignment(
            capability_id=capability_id,
            epoch=epoch,
            primary=primary_ref,
            secondaries=secondaries,
            computed_utc=datetime.now(timezone.utc),
            coordinator=CoordinatorRef(
                node_id=self.node_id,
                instance_id=self.instance_id,
            ),
            reason="deterministic selection",
        )

        self._assignments[capability_id] = assignment
        logger.info(
            f"Assigned {capability_id}: primary={primary_ref.provider_key()}, "
            f"secondaries={len(secondaries)}, epoch={epoch}"
        )

        return assignment

    def get_assignment(self, capability_id: str) -> Optional[ProviderAssignment]:
        """Get current assignment for capability (must have been assigned first)."""
        return self._assignments.get(capability_id)

    def get_all_assignments(self) -> Dict[str, ProviderAssignment]:
        """Get all current assignments."""
        return dict(self._assignments)

    def list_members(self) -> List[Dict[str, Any]]:
        """List all members with their state."""
        now = datetime.now(timezone.utc)
        members = []

        for node_id, member in self._members.items():
            is_live = member.is_live(now)
            age_sec = (now - member.last_heartbeat).total_seconds()

            members.append(
                {
                    "nodeId": node_id,
                    "instanceId": member.instance_id,
                    "health": member.health_status.value,
                    "capabilities": sorted(member.capabilities),
                    "weights": member.weights,
                    "labels": member.labels,
                    "lastHeartbeat": member.last_heartbeat.isoformat(),
                    "ageSec": age_sec,
                    "ttlSec": member.ttl_sec,
                    "isLive": is_live,
                }
            )

        # Sort by last_heartbeat (most recent first)
        members.sort(key=lambda m: m["lastHeartbeat"], reverse=True)
        return members

    def clean_expired(self) -> int:
        """Remove expired members. Returns count removed."""
        now = datetime.now(timezone.utc)
        expired = [
            node_id
            for node_id, member in self._members.items()
            if not member.is_live(now)
        ]

        for node_id in expired:
            self._members.pop(node_id, None)
            logger.info(f"Removed expired member: {node_id}")

        return len(expired)

    def get_stats(self) -> Dict[str, Any]:
        """Get coordinator statistics."""
        now = datetime.now(timezone.utc)
        live_count = sum(1 for m in self._members.values() if m.is_live(now))

        # Capability coverage
        capabilities_seen: Set[str] = set()
        for member in self._members.values():
            capabilities_seen.update(member.capabilities)

        return {
            "nodeId": self.node_id,
            "instanceId": self.instance_id,
            "totalMembers": len(self._members),
            "liveMembers": live_count,
            "totalCapabilities": len(capabilities_seen),
            "assignmentsCached": len(self._assignments),
            "epochCounter": self._epoch_counter,
        }

    def __repr__(self) -> str:
        stats = self.get_stats()
        return (
            f"SwarmMembershipCoordinator("
            f"node={stats['nodeId']}, "
            f"live={stats['liveMembers']}/{stats['totalMembers']}, "
            f"caps={stats['totalCapabilities']}"
            ")"
        )
