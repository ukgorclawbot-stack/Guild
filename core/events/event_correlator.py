#!/usr/bin/env python3
"""
Event Correlator - Detects patterns and correlates related alerts.

Detects:
- Cascading failures (e.g., provider leaves → error rate spike → SLA violation)
- Related events within time window
- Recurring patterns (e.g., high churn every hour)

Reduces alert noise by identifying root causes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Set, Optional
from collections import defaultdict, deque
import logging

from core.webhook import AlertEnvelope

logger = logging.getLogger(__name__)


@dataclass
class CorrelationPattern:
    """Represents a detected correlation between alerts."""

    root_cause_topic: str
    related_topics: Set[str]
    time_window_seconds: int
    occurrence_count: int = 0
    last_occurrence: float = 0.0
    description: str = ""


class EventCorrelator:
    """Correlates alerts to identify patterns and root causes."""

    def __init__(self, correlation_window_seconds: int = 300):
        """Initialize event correlator.

        Args:
            correlation_window_seconds: Time window for correlation analysis (default 5 minutes)
        """
        self.correlation_window_seconds = correlation_window_seconds

        # Event history
        self._events: deque[AlertEnvelope] = deque(maxlen=10000)

        # Detected patterns
        self._patterns: Dict[str, CorrelationPattern] = {}

        # Setup known patterns
        self._setup_known_patterns()

    def _setup_known_patterns(self) -> None:
        """Set up patterns to detect."""

        # Pattern: Provider issues cascade to errors and SLA
        self._patterns["provider_cascade"] = CorrelationPattern(
            root_cause_topic="mesh.provider_churn_high",
            related_topics={"mesh.error_rate_high", "mesh.sla_violation"},
            time_window_seconds=self.correlation_window_seconds,
            description="High provider churn may cause cascading errors and SLA violations",
        )

        # Pattern: Coverage drop causes errors
        self._patterns["coverage_cascade"] = CorrelationPattern(
            root_cause_topic="mesh.capability_coverage_low",
            related_topics={"mesh.error_rate_high"},
            time_window_seconds=self.correlation_window_seconds,
            description="Low capability coverage increases error rate",
        )

        # Pattern: Coordinator issues
        self._patterns["coordinator_cascade"] = CorrelationPattern(
            root_cause_topic="mesh.coordinator_down",
            related_topics={
                "mesh.provider_churn_high",
                "mesh.error_rate_high",
                "mesh.sla_violation",
            },
            time_window_seconds=self.correlation_window_seconds,
            description="Coordinator failure triggers cascading failures",
        )

    def add_event(self, alert: AlertEnvelope) -> None:
        """Add an alert to correlation analysis.

        Args:
            alert: AlertEnvelope to analyze
        """
        self._events.append(alert)
        logger.debug(f"Correlation tracking: {alert.topic}")

    def get_related_alerts(
        self,
        alert: AlertEnvelope,
        window_seconds: Optional[int] = None,
    ) -> List[AlertEnvelope]:
        """Get alerts related to the given alert within time window.

        Args:
            alert: Alert to find correlations for
            window_seconds: Time window (default: self.correlation_window_seconds)

        Returns:
            List of related alerts
        """
        window = window_seconds or self.correlation_window_seconds
        now = alert.timestamp
        window_start = now - window

        # Find events in window that match known patterns
        related = []

        for event in self._events:
            if event.timestamp < window_start:
                continue
            if event.timestamp > now:
                continue
            if event.topic == alert.topic:
                continue

            # Check if this event is related to any known pattern
            for pattern in self._patterns.values():
                if (
                    alert.topic == pattern.root_cause_topic
                    and event.topic in pattern.related_topics
                ):
                    related.append(event)
                elif (
                    event.topic == pattern.root_cause_topic
                    and alert.topic in pattern.related_topics
                ):
                    related.append(event)

        return related

    def detect_cascades(
        self, lookback_seconds: Optional[int] = None
    ) -> List[tuple[str, List[str]]]:
        """Detect cascading failure patterns.

        Args:
            lookback_seconds: How far back to analyze

        Returns:
            List of (root_cause_topic, [related_topics]) tuples
        """
        lookback = lookback_seconds or (self.correlation_window_seconds * 2)
        now = datetime.now(timezone.utc).timestamp()
        window_start = now - lookback

        cascades = []

        for pattern_id, pattern in self._patterns.items():
            # Find root cause events in lookback window
            root_events = [
                e
                for e in self._events
                if e.topic == pattern.root_cause_topic and e.timestamp >= window_start
            ]

            if not root_events:
                continue

            # For each root cause, find related events
            for root_event in root_events:
                related_topics = []

                for related_topic in pattern.related_topics:
                    related_events = [
                        e
                        for e in self._events
                        if e.topic == related_topic
                        and e.timestamp >= root_event.timestamp
                        and e.timestamp
                        <= root_event.timestamp + pattern.time_window_seconds
                    ]

                    if related_events:
                        related_topics.append(related_topic)

                        # Update pattern stats
                        pattern.occurrence_count += 1
                        pattern.last_occurrence = now

                if related_topics:
                    cascades.append((pattern.root_cause_topic, related_topics))
                    logger.info(
                        f"Detected cascade: {pattern.root_cause_topic} → {related_topics}"
                    )

        return cascades

    def get_root_cause(self, alert: AlertEnvelope) -> Optional[AlertEnvelope]:
        """Identify the likely root cause for an alert.

        Args:
            alert: Alert to analyze

        Returns:
            AlertEnvelope of root cause, or None if no pattern matches
        """
        related = self.get_related_alerts(alert)

        if not related:
            return None

        # Find the earliest related event (most likely root cause)
        return min(related, key=lambda e: e.timestamp)

    def get_recurring_patterns(self) -> List[CorrelationPattern]:
        """Get patterns that have occurred multiple times.

        Returns:
            List of CorrelationPattern that have occurred > 1 time
        """
        return [p for p in self._patterns.values() if p.occurrence_count > 0]

    def get_recent_events(self, limit: int = 50) -> List[AlertEnvelope]:
        """Get recent events in order.

        Args:
            limit: Maximum number of events

        Returns:
            List of recent events (newest first)
        """
        return list(reversed(list(self._events)[-limit:]))

    def get_event_stats(self) -> Dict[str, int]:
        """Get statistics about tracked events.

        Returns:
            Dictionary with event statistics
        """
        now = datetime.now(timezone.utc).timestamp()
        recent_window = now - (self.correlation_window_seconds * 2)

        recent_events = [e for e in self._events if e.timestamp >= recent_window]

        topic_counts = defaultdict(int)
        for event in recent_events:
            topic_counts[event.topic] += 1

        return {
            "total_events": len(self._events),
            "recent_events": len(recent_events),
            "unique_topics": len(topic_counts),
            "top_topic_count": max(topic_counts.values()) if topic_counts else 0,
        }

    def reset(self) -> None:
        """Reset all state (for testing)."""
        self._events.clear()
        for pattern in self._patterns.values():
            pattern.occurrence_count = 0
            pattern.last_occurrence = 0.0


# Global singleton
_EVENT_CORRELATOR = None


def get_event_correlator() -> EventCorrelator:
    """Get singleton event correlator instance."""
    global _EVENT_CORRELATOR
    if _EVENT_CORRELATOR is None:
        _EVENT_CORRELATOR = EventCorrelator()
    return _EVENT_CORRELATOR


def reset_event_correlator() -> None:
    """Reset singleton (for testing)."""
    global _EVENT_CORRELATOR
    if _EVENT_CORRELATOR:
        _EVENT_CORRELATOR.reset()
    _EVENT_CORRELATOR = None
