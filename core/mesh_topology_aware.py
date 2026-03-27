"""Topology-aware scheduling for Kubernetes environments.

Enables intelligent provider selection based on:
- Availability zones (region-based placement)
- Pod topology spread constraints
- Node affinity and pod affinity rules
- Cost zones and tier classifications
- Failover topology awareness
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set
from enum import Enum

from loguru import logger


class TopologyDomain(Enum):
    """Kubernetes topology domains."""

    HOSTNAME = "kubernetes.io/hostname"
    ZONE = "topology.kubernetes.io/zone"
    REGION = "topology.kubernetes.io/region"
    INSTANCE_TYPE = "node.kubernetes.io/instance-type"
    ARCH = "kubernetes.io/arch"
    OS = "kubernetes.io/os"


@dataclass
class TopologySpreadConstraint:
    """Kubernetes Pod Topology Spread Constraint.

    Ensures pods are evenly spread across topology domains.
    """

    max_skew: int
    topology_key: str  # e.g., "topology.kubernetes.io/zone"
    when_unsatisfiable: str = "DoNotSchedule"  # or "ScheduleAnyway"
    label_selector: Dict[str, str] = field(default_factory=dict)

    def calculate_spread_score(
        self,
        current_topology_value: str,
        distribution: Dict[str, int],
        total_pods: int = 0,
    ) -> float:
        """Calculate spread score for this topology (0.0-1.0, higher = better spread).

        Args:
            current_topology_value: Value of topology key for this pod.
            distribution: Map of topology value -> pod count.
            total_pods: Total pods in the system.

        Returns:
            Spread score (0.0-1.0).
        """
        if total_pods == 0:
            return 1.0  # No constraints yet

        # Count pods in current topology value
        current_count = distribution.get(current_topology_value, 0)

        # Calculate average distribution
        unique_zones = len(distribution)
        if unique_zones == 0:
            return 1.0

        avg_per_zone = total_pods / unique_zones

        # Score based on how close we are to even distribution
        # Lower count = higher score (we want to fill empty zones)
        if current_count == 0:
            return 1.0  # Perfect for empty zone

        # Penalize if significantly above average
        skew = current_count - avg_per_zone
        if skew > self.max_skew:
            return max(0.0, 1.0 - (skew - self.max_skew) / (self.max_skew * 2))

        return 0.8  # Base score for acceptable skew


@dataclass
class TopologyAffinity:
    """Kubernetes topology affinity rules.

    Attributes:
        required_terms: Hard constraints (podium affinity).
        preferred_terms: Soft constraints with weights.
        weight: Overall weight of this affinity (1-100).
    """

    required_terms: List[Dict[str, str]] = field(default_factory=list)
    preferred_terms: List[tuple[Dict[str, str], int]] = field(default_factory=list)
    weight: int = 50  # Default weight for affinity contribution

    def matches_required(self, provider_affinity: Dict[str, str]) -> bool:
        """Check if provider matches all required terms.

        Args:
            provider_affinity: Provider's affinity labels.

        Returns:
            True if all required terms match.
        """
        if not self.required_terms:
            return True

        for term in self.required_terms:
            match = all(
                provider_affinity.get(key) == value for key, value in term.items()
            )
            if not match:
                return False

        return True

    def score_preferred(self, provider_affinity: Dict[str, str]) -> float:
        """Score how well provider matches preferred terms.

        Args:
            provider_affinity: Provider's affinity labels.

        Returns:
            Score (0.0-1.0).
        """
        if not self.preferred_terms:
            return 0.5  # Neutral if no preferences

        total_weight = sum(weight for _, weight in self.preferred_terms)
        if total_weight == 0:
            return 0.5

        matched_weight = 0
        for term, weight in self.preferred_terms:
            match = all(
                provider_affinity.get(key) == value for key, value in term.items()
            )
            if match:
                matched_weight += weight

        return matched_weight / total_weight


@dataclass
class TopologyInfo:
    """Kubernetes topology information for a provider.

    Attributes:
        zone: Availability zone (e.g., "us-west-2a").
        region: Region (e.g., "us-west-2").
        hostname: Node hostname.
        instance_type: Node instance type (e.g., "m5.large").
        arch: Architecture (e.g., "amd64").
        os: Operating system (e.g., "linux").
    """

    zone: Optional[str] = None
    region: Optional[str] = None
    hostname: Optional[str] = None
    instance_type: Optional[str] = None
    arch: Optional[str] = None
    os: Optional[str] = None

    def to_affinity_dict(self) -> Dict[str, str]:
        """Convert to affinity labels dictionary."""
        result = {}
        if self.zone:
            result["topology.kubernetes.io/zone"] = self.zone
        if self.region:
            result["topology.kubernetes.io/region"] = self.region
        if self.hostname:
            result["kubernetes.io/hostname"] = self.hostname
        if self.instance_type:
            result["node.kubernetes.io/instance-type"] = self.instance_type
        if self.arch:
            result["kubernetes.io/arch"] = self.arch
        if self.os:
            result["kubernetes.io/os"] = self.os
        return result

    @staticmethod
    def from_dict(data: Dict[str, str]) -> TopologyInfo:
        """Create from dictionary."""
        return TopologyInfo(
            zone=data.get("zone"),
            region=data.get("region"),
            hostname=data.get("hostname"),
            instance_type=data.get("instanceType"),
            arch=data.get("arch"),
            os=data.get("os"),
        )

    def extract_zone(self) -> Optional[str]:
        """Extract zone identifier."""
        return self.zone

    def extract_region(self) -> Optional[str]:
        """Extract region identifier."""
        return self.region


class TopologyAwareScheduler:
    """Kubernetes-aware provider scheduler.

    Selects providers based on topology constraints and affinity rules.
    """

    def __init__(self) -> None:
        """Initialize scheduler."""
        # Track pod distribution per topology domain
        self.zone_distribution: Dict[str, int] = {}
        self.region_distribution: Dict[str, int] = {}
        self.hostname_distribution: Dict[str, int] = {}

        # Total pods scheduled
        self.total_pods_scheduled = 0

    def update_distribution(self, provider_topology: TopologyInfo) -> None:
        """Update distribution tracking when pod is scheduled.

        Args:
            provider_topology: Topology of scheduled provider.
        """
        if provider_topology.zone:
            self.zone_distribution[provider_topology.zone] = (
                self.zone_distribution.get(provider_topology.zone, 0) + 1
            )

        if provider_topology.region:
            self.region_distribution[provider_topology.region] = (
                self.region_distribution.get(provider_topology.region, 0) + 1
            )

        if provider_topology.hostname:
            self.hostname_distribution[provider_topology.hostname] = (
                self.hostname_distribution.get(provider_topology.hostname, 0) + 1
            )

        self.total_pods_scheduled += 1

    def score_topology_spread(
        self,
        provider_topology: TopologyInfo,
        constraints: List[TopologySpreadConstraint],
    ) -> float:
        """Score provider based on topology spread constraints.

        Args:
            provider_topology: Provider's topology.
            constraints: Spread constraints to evaluate.

        Returns:
            Score (0.0-1.0, higher = better).
        """
        if not constraints:
            return 0.5  # Neutral

        scores = []

        for constraint in constraints:
            if constraint.topology_key == TopologyDomain.ZONE.value:
                zone = provider_topology.zone
                if zone:
                    score = constraint.calculate_spread_score(
                        zone,
                        self.zone_distribution,
                        self.total_pods_scheduled,
                    )
                    scores.append(score)

            elif constraint.topology_key == TopologyDomain.REGION.value:
                region = provider_topology.region
                if region:
                    score = constraint.calculate_spread_score(
                        region,
                        self.region_distribution,
                        self.total_pods_scheduled,
                    )
                    scores.append(score)

            elif constraint.topology_key == TopologyDomain.HOSTNAME.value:
                hostname = provider_topology.hostname
                if hostname:
                    score = constraint.calculate_spread_score(
                        hostname,
                        self.hostname_distribution,
                        self.total_pods_scheduled,
                    )
                    scores.append(score)

        # Return average score
        return sum(scores) / len(scores) if scores else 0.5

    def score_affinity(
        self,
        provider_topology: TopologyInfo,
        required_affinity: Optional[TopologyAffinity] = None,
        preferred_affinity: Optional[TopologyAffinity] = None,
    ) -> float:
        """Score provider based on topology affinity rules.

        Args:
            provider_topology: Provider's topology.
            required_affinity: Hard constraints.
            preferred_affinity: Soft constraints.

        Returns:
            Score (0.0-1.0, higher = better).
        """
        provider_affinity = provider_topology.to_affinity_dict()

        # Check required affinity
        if required_affinity:
            if not required_affinity.matches_required(provider_affinity):
                return 0.0  # Hard constraint violated
            # If required is satisfied but no preferred, score 0.5
            if not preferred_affinity:
                return 0.5

        # Score preferred affinity
        if preferred_affinity:
            return preferred_affinity.score_preferred(provider_affinity)

        return 0.5  # Neutral

    def score_zone_locality(
        self,
        provider_topology: TopologyInfo,
        preferred_zones: Optional[List[str]] = None,
        preferred_regions: Optional[List[str]] = None,
    ) -> float:
        """Score provider based on zone/region locality preferences.

        Args:
            provider_topology: Provider's topology.
            preferred_zones: List of preferred zones.
            preferred_regions: List of preferred regions.

        Returns:
            Score (0.0-1.0).
        """
        scores = []

        if preferred_zones and provider_topology.zone:
            if provider_topology.zone in preferred_zones:
                scores.append(1.0)
            else:
                scores.append(0.3)  # Penalize non-preferred zone

        if preferred_regions and provider_topology.region:
            if provider_topology.region in preferred_regions:
                scores.append(1.0)
            else:
                scores.append(0.5)  # Less penalty for non-preferred region

        return sum(scores) / len(scores) if scores else 0.5

    def score_zone_failover(
        self,
        provider_topology: TopologyInfo,
        failed_zones: Set[str],
    ) -> float:
        """Score provider for failover (prefer different zones than failed).

        Args:
            provider_topology: Provider's topology.
            failed_zones: Set of failed zone IDs.

        Returns:
            Score (0.0-1.0, higher = better for failover).
        """
        if not provider_topology.zone:
            return 0.5  # Unknown

        if provider_topology.zone in failed_zones:
            return 0.0  # In failed zone

        return 1.0  # In different zone (good for failover)

    def select_best_provider_for_topology(
        self,
        providers: List[Dict[str, Any]],
        spread_constraints: Optional[List[TopologySpreadConstraint]] = None,
        required_affinity: Optional[TopologyAffinity] = None,
        preferred_affinity: Optional[TopologyAffinity] = None,
        preferred_zones: Optional[List[str]] = None,
        preferred_regions: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Select best provider considering topology constraints.

        Args:
            providers: List of provider entries.
            spread_constraints: Topology spread constraints.
            required_affinity: Hard affinity constraints.
            preferred_affinity: Soft affinity preferences.
            preferred_zones: List of preferred zones.
            preferred_regions: List of preferred regions.

        Returns:
            Best provider or None if no valid provider.
        """
        if not providers:
            return None

        scores = []

        for provider in providers:
            try:
                # Extract topology info
                topology_data = provider.get("topology", {})
                topology = (
                    TopologyInfo.from_dict(topology_data)
                    if topology_data
                    else TopologyInfo()
                )

                # Skip if required affinity not met
                if required_affinity and not required_affinity.matches_required(
                    topology.to_affinity_dict()
                ):
                    continue

                # Calculate composite score
                score_components = []
                weights = []

                # Spread constraint score
                if spread_constraints:
                    spread_score = self.score_topology_spread(
                        topology, spread_constraints
                    )
                    score_components.append(spread_score)
                    weights.append(0.3)

                # Affinity score
                affinity_score = self.score_affinity(
                    topology, required_affinity, preferred_affinity
                )
                score_components.append(affinity_score)
                weights.append(0.3)

                # Locality score
                locality_score = self.score_zone_locality(
                    topology, preferred_zones, preferred_regions
                )
                score_components.append(locality_score)
                weights.append(0.4)

                # Composite score
                total_weight = sum(weights)
                composite = (
                    sum(s * w for s, w in zip(score_components, weights)) / total_weight
                    if total_weight > 0
                    else 0.5
                )

                scores.append((provider, composite))

            except Exception as e:
                logger.error(f"Error scoring provider: {e}")
                continue

        if not scores:
            return None

        # Return highest-scoring provider
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[0][0]

    def get_stats(self) -> Dict[str, Any]:
        """Get scheduler statistics.

        Returns:
            Statistics dictionary.
        """
        return {
            "total_pods_scheduled": self.total_pods_scheduled,
            "unique_zones": len(self.zone_distribution),
            "unique_regions": len(self.region_distribution),
            "unique_hosts": len(self.hostname_distribution),
            "zone_distribution": self.zone_distribution.copy(),
            "region_distribution": self.region_distribution.copy(),
        }


class ZoneFailoverManager:
    """Manages zone failover detection and provider selection.

    Tracks zone health and avoids unhealthy zones.
    """

    def __init__(self) -> None:
        """Initialize failover manager."""
        self.failed_zones: Set[str] = set()
        self.zone_errors: Dict[str, int] = {}  # zone -> error count
        self.error_threshold = 5

    def report_zone_error(self, zone: str) -> int:
        """Report error in zone.

        Args:
            zone: Zone identifier.

        Returns:
            Current error count for zone.
        """
        self.zone_errors[zone] = self.zone_errors.get(zone, 0) + 1

        if self.zone_errors[zone] >= self.error_threshold:
            self.failed_zones.add(zone)
            logger.warning(
                f"Zone {zone} marked as failed (error count: {self.zone_errors[zone]})"
            )

        return self.zone_errors[zone]

    def clear_zone_errors(self, zone: str) -> None:
        """Clear errors for zone (zone recovered).

        Args:
            zone: Zone identifier.
        """
        if zone in self.failed_zones:
            self.failed_zones.remove(zone)
            logger.info(f"Zone {zone} recovered")

        self.zone_errors.pop(zone, None)

    def is_zone_healthy(self, zone: str) -> bool:
        """Check if zone is healthy.

        Args:
            zone: Zone identifier.

        Returns:
            True if zone is healthy.
        """
        return zone not in self.failed_zones

    def get_healthy_providers(
        self,
        providers: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Filter providers by zone health.

        Args:
            providers: List of provider entries.

        Returns:
            Providers in healthy zones (or all if no failed zones).
        """
        if not self.failed_zones:
            return providers

        healthy = []
        for provider in providers:
            topology_data = provider.get("topology", {})
            if topology_data:
                zone = topology_data.get("zone")
                if zone and self.is_zone_healthy(zone):
                    healthy.append(provider)
                elif not zone:
                    healthy.append(provider)  # Unknown zone, allow

        return healthy if healthy else providers  # Fallback to all if no healthy

    def get_stats(self) -> Dict[str, Any]:
        """Get failover manager statistics.

        Returns:
            Statistics dictionary.
        """
        return {
            "failed_zones": list(self.failed_zones),
            "zone_error_counts": self.zone_errors.copy(),
            "error_threshold": self.error_threshold,
        }
