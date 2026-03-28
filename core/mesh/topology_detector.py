#!/usr/bin/env python3
"""
Mesh Topology Detector - Tracks topology changes and computes health metrics.

Monitors:
- Provider join/leave events
- Capability discovery/expiry
- Provider churn rate (joins + leaves per minute)
- Capability discovery rate (discoveries per minute)
- Overall mesh health score
- Provider availability percentage
- Capability coverage percentage

Exports metrics to MetricsHub.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Dict, Set, Optional, Tuple
from collections import defaultdict, deque
import logging

logger = logging.getLogger(__name__)


@dataclass
class ProviderSnapshot:
    """Snapshot of a provider at a point in time."""

    provider_key: str
    capabilities: Set[str]
    last_seen: float
    is_healthy: bool = True


@dataclass
class TopologyEvent:
    """A topology event (provider join/leave, capability discovery)."""

    event_type: str  # "provider_join", "provider_leave", "capability_discovered"
    timestamp: float
    subject: str  # provider_key or capability_id
    details: Dict[str, str] = field(default_factory=dict)


class TopologyDetector:
    """Detects and tracks mesh topology changes."""

    def __init__(self, history_window_minutes: int = 5):
        """Initialize topology detector.

        Args:
            history_window_minutes: Keep event history for this many minutes
        """
        self.history_window_minutes = history_window_minutes

        # Current state
        self._providers: Dict[str, ProviderSnapshot] = {}
        self._capabilities: Dict[str, Set[str]] = defaultdict(
            set
        )  # capability_id -> provider_keys

        # Event history (rolling window)
        self._events: deque[TopologyEvent] = deque(maxlen=10000)

        # Metrics
        self._provider_join_count = 0
        self._provider_leave_count = 0
        self._capability_discovery_count = 0

        self._last_snapshot_time = datetime.now(timezone.utc).timestamp()

    def add_provider(
        self,
        provider_key: str,
        capabilities: Set[str],
        is_healthy: bool = True,
    ) -> None:
        """Record provider join event.

        Args:
            provider_key: Unique provider identifier
            capabilities: Set of capabilities this provider offers
            is_healthy: Whether provider is healthy
        """
        now = datetime.now(timezone.utc).timestamp()

        # Check if this is actually a new provider
        is_new = provider_key not in self._providers

        # Update provider record
        self._providers[provider_key] = ProviderSnapshot(
            provider_key=provider_key,
            capabilities=capabilities.copy(),
            last_seen=now,
            is_healthy=is_healthy,
        )

        # Track join event if new
        if is_new:
            self._provider_join_count += 1
            self._events.append(
                TopologyEvent(
                    event_type="provider_join",
                    timestamp=now,
                    subject=provider_key,
                    details={"capability_count": str(len(capabilities))},
                )
            )
            logger.debug(
                f"Provider joined: {provider_key} ({len(capabilities)} capabilities)"
            )

        # Track new capabilities
        for cap_id in capabilities:
            if provider_key not in self._capabilities[cap_id]:
                self._capabilities[cap_id].add(provider_key)
                self._capability_discovery_count += 1
                self._events.append(
                    TopologyEvent(
                        event_type="capability_discovered",
                        timestamp=now,
                        subject=cap_id,
                        details={"provider": provider_key},
                    )
                )

    def remove_provider(self, provider_key: str) -> None:
        """Record provider leave event.

        Args:
            provider_key: Provider that is leaving
        """
        if provider_key not in self._providers:
            return

        now = datetime.now(timezone.utc).timestamp()

        # Remove provider
        provider = self._providers.pop(provider_key)

        # Update capability registry
        for cap_id in provider.capabilities:
            self._capabilities[cap_id].discard(provider_key)
            if not self._capabilities[cap_id]:
                del self._capabilities[cap_id]

        # Track leave event
        self._provider_leave_count += 1
        self._events.append(
            TopologyEvent(
                event_type="provider_leave",
                timestamp=now,
                subject=provider_key,
                details={"capability_count": str(len(provider.capabilities))},
            )
        )
        logger.debug(f"Provider left: {provider_key}")

    def update_provider_health(self, provider_key: str, is_healthy: bool) -> None:
        """Update provider health status.

        Args:
            provider_key: Provider identifier
            is_healthy: New health status
        """
        if provider_key in self._providers:
            self._providers[provider_key].is_healthy = is_healthy

    def mark_provider_unhealthy(self, provider_key: str) -> None:
        """Mark provider as unhealthy (heartbeat timeout, etc)."""
        self.update_provider_health(provider_key, False)

    def get_churn_rate(self) -> float:
        """Get provider churn rate (joins + leaves per minute).

        Returns:
            Churn rate as events per minute
        """
        now = datetime.now(timezone.utc).timestamp()
        window_start = now - (self.history_window_minutes * 60)

        # Count join and leave events in window
        join_count = sum(
            1
            for e in self._events
            if e.event_type == "provider_join" and e.timestamp >= window_start
        )
        leave_count = sum(
            1
            for e in self._events
            if e.event_type == "provider_leave" and e.timestamp >= window_start
        )

        total_events = join_count + leave_count
        minutes = self.history_window_minutes

        return total_events / minutes if minutes > 0 else 0.0

    def get_discovery_rate(self) -> float:
        """Get capability discovery rate (discoveries per minute).

        Returns:
            Discovery rate as events per minute
        """
        now = datetime.now(timezone.utc).timestamp()
        window_start = now - (self.history_window_minutes * 60)

        discovery_count = sum(
            1
            for e in self._events
            if e.event_type == "capability_discovered" and e.timestamp >= window_start
        )

        minutes = self.history_window_minutes
        return discovery_count / minutes if minutes > 0 else 0.0

    def get_provider_availability(self) -> float:
        """Get provider availability percentage.

        Returns:
            Percentage of providers that are healthy (0-100)
        """
        if not self._providers:
            return 100.0  # No providers = 100% available (trivial case)

        healthy_count = sum(1 for p in self._providers.values() if p.is_healthy)

        return (healthy_count / len(self._providers)) * 100.0

    def get_capability_coverage(self) -> float:
        """Get capability coverage percentage.

        Returns:
            Percentage of capabilities that have at least one provider (0-100)
        """
        # This would need knowledge of total possible capabilities
        # For now, we return coverage of "known" capabilities
        if not self._capabilities:
            return 0.0

        covered = sum(1 for providers in self._capabilities.values() if providers)

        return (
            (covered / len(self._capabilities)) * 100.0 if self._capabilities else 0.0
        )

    def compute_health_score(self) -> float:
        """Compute overall mesh health score (0-100).

        Factors:
        - Provider availability (40%)
        - Low churn rate (30%)
        - High capability coverage (20%)
        - Low error rate (10% - would come from metrics)

        Returns:
            Health score (0-100)
        """
        availability = self.get_provider_availability()

        # Churn: target is < 1 event per minute
        churn_rate = self.get_churn_rate()
        churn_score = min(100.0, max(0.0, 100.0 - (churn_rate * 20)))

        coverage = self.get_capability_coverage()

        # Weighted calculation
        health_score = (
            (availability * 0.4)
            + (churn_score * 0.3)
            + (coverage * 0.2)
            + (100.0 * 0.1)  # Error rate would be subtracted here
        )

        return min(100.0, max(0.0, health_score))

    def get_provider_count(self) -> int:
        """Get count of healthy providers."""
        return sum(1 for p in self._providers.values() if p.is_healthy)

    def get_unhealthy_provider_count(self) -> int:
        """Get count of unhealthy providers."""
        return sum(1 for p in self._providers.values() if not p.is_healthy)

    def get_capability_count(self) -> int:
        """Get count of unique capabilities with at least one provider."""
        return len([c for c in self._capabilities.values() if c])

    def get_providers_for_capability(self, capability_id: str) -> Set[str]:
        """Get providers that offer a capability.

        Args:
            capability_id: Capability identifier

        Returns:
            Set of provider keys
        """
        return self._capabilities.get(capability_id, set()).copy()

    def get_capabilities_for_provider(self, provider_key: str) -> Set[str]:
        """Get capabilities offered by a provider.

        Args:
            provider_key: Provider identifier

        Returns:
            Set of capability IDs
        """
        if provider_key not in self._providers:
            return set()
        return self._providers[provider_key].capabilities.copy()

    def get_recent_events(self, limit: int = 100) -> list[TopologyEvent]:
        """Get recent topology events.

        Args:
            limit: Maximum number of events to return

        Returns:
            List of recent events (newest first)
        """
        return list(reversed(list(self._events)[-limit:]))

    def get_stats(self) -> Dict[str, float | int]:
        """Get comprehensive topology statistics.

        Returns:
            Dictionary with topology statistics
        """
        now = datetime.now(timezone.utc).timestamp()
        elapsed_seconds = now - self._last_snapshot_time
        self._last_snapshot_time = now

        return {
            "total_providers": len(self._providers),
            "healthy_providers": self.get_provider_count(),
            "unhealthy_providers": self.get_unhealthy_provider_count(),
            "unique_capabilities": self.get_capability_count(),
            "provider_churn_rate": self.get_churn_rate(),
            "capability_discovery_rate": self.get_discovery_rate(),
            "provider_availability_percent": self.get_provider_availability(),
            "capability_coverage_percent": self.get_capability_coverage(),
            "health_score": self.compute_health_score(),
            "total_join_events": self._provider_join_count,
            "total_leave_events": self._provider_leave_count,
            "total_discovery_events": self._capability_discovery_count,
        }


# Global singleton
_TOPOLOGY_DETECTOR = None


def get_topology_detector() -> TopologyDetector:
    """Get singleton topology detector instance."""
    global _TOPOLOGY_DETECTOR
    if _TOPOLOGY_DETECTOR is None:
        _TOPOLOGY_DETECTOR = TopologyDetector()
    return _TOPOLOGY_DETECTOR


def reset_topology_detector() -> None:
    """Reset singleton (mainly for testing)."""
    global _TOPOLOGY_DETECTOR
    _TOPOLOGY_DETECTOR = None
