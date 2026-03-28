"""
Event Correlator - Groups related incidents for pattern extraction

Correlates incidents across:
- Service boundaries
- Regional boundaries
- Time windows
- Metric types

Phase 2B Tier 2 Track 2: Pattern extraction engine
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Set
from enum import Enum
import uuid
import logging

logger = logging.getLogger(__name__)


class CorrelationType(str, Enum):
    """Types of incident correlation."""

    SAME_SERVICE = "same_service"
    SAME_REGION = "same_region"
    CASCADE = "cascade"
    TEMPORAL = "temporal"
    METRIC_RELATED = "metric_related"


@dataclass
class IncidentReference:
    """Reference to an incident for correlation."""

    incident_id: str
    service: str
    region: str
    timestamp: datetime
    severity: str
    metric_name: Optional[str] = None
    anomaly_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "incident_id": self.incident_id,
            "service": self.service,
            "region": self.region,
            "timestamp": self.timestamp.isoformat(),
            "severity": self.severity,
            "metric_name": self.metric_name,
            "anomaly_id": self.anomaly_id,
        }


@dataclass
class CorrelationLink:
    """Link between related incidents."""

    incident_1_id: str
    incident_2_id: str
    correlation_type: CorrelationType
    confidence: float  # 0.0 to 1.0
    reason: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "incident_1_id": self.incident_1_id,
            "incident_2_id": self.incident_2_id,
            "correlation_type": self.correlation_type.value,
            "confidence": self.confidence,
            "reason": self.reason,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class IncidentGroup:
    """Group of correlated incidents."""

    group_id: str
    incidents: List[IncidentReference] = field(default_factory=list)
    links: List[CorrelationLink] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "group_id": self.group_id,
            "incident_count": len(self.incidents),
            "incidents": [i.to_dict() for i in self.incidents],
            "links": [l.to_dict() for l in self.links],
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class EventCorrelator:
    """Correlates incidents into groups for pattern extraction.

    Heuristics:
    - SAME_SERVICE: Incidents affecting same service (temporal window: 5 min)
    - SAME_REGION: Incidents in same region (temporal window: 5 min)
    - CASCADE: Different services in same region (temporal order matters)
    - TEMPORAL: Incidents within 2 minute window (strong indicator of related cause)
    - METRIC_RELATED: Same metric type affected (confidence boost)
    """

    def __init__(
        self,
        temporal_window_seconds: int = 300,  # 5 minutes
        cascade_window_seconds: int = 600,  # 10 minutes
        min_confidence_threshold: float = 0.5,
    ):
        """Initialize event correlator.

        Args:
            temporal_window_seconds: Window for temporal correlation (default: 5 min)
            cascade_window_seconds: Window for cascade detection (default: 10 min)
            min_confidence_threshold: Minimum confidence to create link (default: 0.5)
        """
        self.temporal_window = timedelta(seconds=temporal_window_seconds)
        self.cascade_window = timedelta(seconds=cascade_window_seconds)
        self.min_confidence = min_confidence_threshold

        self.incidents: Dict[str, IncidentReference] = {}
        self.groups: Dict[str, IncidentGroup] = {}
        self.correlation_count = 0

    def add_incident(
        self,
        incident_id: str,
        service: str,
        region: str,
        timestamp: datetime,
        severity: str,
        metric_name: Optional[str] = None,
        anomaly_id: Optional[str] = None,
    ) -> IncidentGroup:
        """Add incident and correlate with existing incidents.

        Args:
            incident_id: Unique incident ID
            service: Affected service
            region: Region where incident occurred
            timestamp: Incident timestamp
            severity: Incident severity
            metric_name: Optional affected metric
            anomaly_id: Optional related anomaly ID

        Returns:
            IncidentGroup containing this incident (new or existing)
        """
        # Create incident reference
        incident = IncidentReference(
            incident_id=incident_id,
            service=service,
            region=region,
            timestamp=timestamp,
            severity=severity,
            metric_name=metric_name,
            anomaly_id=anomaly_id,
        )

        self.incidents[incident_id] = incident

        # Find correlation candidates
        candidates = self._find_correlation_candidates(incident)

        if not candidates:
            # Create new group
            group = IncidentGroup(group_id=str(uuid.uuid4()))
            group.incidents.append(incident)
            self.groups[group.group_id] = group
            return group

        # Correlate with existing groups
        target_group = None
        for candidate_group_id, links in candidates:
            if target_group is None:
                target_group = self.groups[candidate_group_id]
            else:
                # Merge groups if multiple candidates
                self._merge_groups(target_group, self.groups[candidate_group_id])

        # Add incident to group
        target_group.incidents.append(incident)
        target_group.updated_at = datetime.now(timezone.utc)

        # Add correlation links
        for link in links:
            if link.confidence >= self.min_confidence:
                target_group.links.append(link)
                self.correlation_count += 1

        return target_group

    def _find_correlation_candidates(
        self, incident: IncidentReference
    ) -> List[tuple[str, List[CorrelationLink]]]:
        """Find groups that might correlate with this incident.

        Returns:
            List of (group_id, [links]) tuples
        """
        candidates = []

        for group in self.groups.values():
            links = []

            for other in group.incidents:
                # Time-based correlation
                time_diff = abs((incident.timestamp - other.timestamp).total_seconds())

                # SAME_SERVICE: Same service within temporal window
                if (
                    incident.service == other.service
                    and time_diff <= self.temporal_window.total_seconds()
                ):
                    links.append(
                        CorrelationLink(
                            incident_1_id=incident.incident_id,
                            incident_2_id=other.incident_id,
                            correlation_type=CorrelationType.SAME_SERVICE,
                            confidence=0.95 if time_diff < 60 else 0.75,
                            reason=f"Same service ({incident.service}) within {int(time_diff)}s",
                        )
                    )

                # SAME_REGION: Same region within temporal window
                if (
                    incident.region == other.region
                    and time_diff <= self.temporal_window.total_seconds()
                ):
                    links.append(
                        CorrelationLink(
                            incident_1_id=incident.incident_id,
                            incident_2_id=other.incident_id,
                            correlation_type=CorrelationType.SAME_REGION,
                            confidence=0.85 if time_diff < 120 else 0.65,
                            reason=f"Same region ({incident.region}) within {int(time_diff)}s",
                        )
                    )

                # TEMPORAL: Very close in time (likely same root cause)
                if time_diff <= 120:  # Within 2 minutes
                    links.append(
                        CorrelationLink(
                            incident_1_id=incident.incident_id,
                            incident_2_id=other.incident_id,
                            correlation_type=CorrelationType.TEMPORAL,
                            confidence=0.9,
                            reason=f"Temporal proximity ({int(time_diff)}s)",
                        )
                    )

                # CASCADE: Different services in same region (temporal order matters)
                if (
                    incident.service != other.service
                    and incident.region == other.region
                    and 0 < time_diff <= self.cascade_window.total_seconds()
                ):
                    # Incident happens after other (potential cascade)
                    if incident.timestamp > other.timestamp:
                        links.append(
                            CorrelationLink(
                                incident_1_id=other.incident_id,
                                incident_2_id=incident.incident_id,
                                correlation_type=CorrelationType.CASCADE,
                                confidence=0.8 if time_diff < 300 else 0.6,
                                reason=f"Potential cascade: {other.service} → {incident.service} ({int(time_diff)}s)",
                            )
                        )

                # METRIC_RELATED: Same metric type affected
                if (
                    incident.metric_name
                    and other.metric_name
                    and incident.metric_name == other.metric_name
                ):
                    links.append(
                        CorrelationLink(
                            incident_1_id=incident.incident_id,
                            incident_2_id=other.incident_id,
                            correlation_type=CorrelationType.METRIC_RELATED,
                            confidence=0.8,
                            reason=f"Same metric affected ({incident.metric_name})",
                        )
                    )

            if links:
                candidates.append((group.group_id, links))

        return candidates

    def _merge_groups(self, target: IncidentGroup, source: IncidentGroup):
        """Merge source group into target group.

        Args:
            target: Target group (will receive incidents)
            source: Source group (will be merged)
        """
        target.incidents.extend(source.incidents)
        target.links.extend(source.links)
        target.updated_at = datetime.now(timezone.utc)

        # Remove source group
        del self.groups[source.group_id]

    def get_group(self, group_id: str) -> Optional[IncidentGroup]:
        """Get group by ID.

        Args:
            group_id: Group ID

        Returns:
            IncidentGroup or None
        """
        return self.groups.get(group_id)

    def get_groups(
        self, min_incidents: int = 1, active_only: bool = True
    ) -> List[IncidentGroup]:
        """Get groups matching criteria.

        Args:
            min_incidents: Minimum incidents in group (default: 1)
            active_only: Only recent groups (< 1 hour old)

        Returns:
            List of IncidentGroup objects
        """
        result = []
        cutoff = datetime.now(timezone.utc) - timedelta(hours=1)

        for group in self.groups.values():
            if len(group.incidents) < min_incidents:
                continue
            if active_only and group.created_at < cutoff:
                continue
            result.append(group)

        return result

    def get_stats(self) -> Dict[str, Any]:
        """Get correlator statistics.

        Returns:
            Dictionary with stats
        """
        all_groups = list(self.groups.values())
        active_groups = self.get_groups(active_only=True)
        correlated_groups = [g for g in all_groups if len(g.links) > 0]

        return {
            "total_incidents": len(self.incidents),
            "total_groups": len(all_groups),
            "active_groups": len(active_groups),
            "correlated_groups": len(correlated_groups),
            "total_correlations": self.correlation_count,
            "avg_incidents_per_group": (
                sum(len(g.incidents) for g in all_groups) / len(all_groups)
                if all_groups
                else 0
            ),
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }


# Global singleton
_correlator: Optional[EventCorrelator] = None


def get_event_correlator() -> EventCorrelator:
    """Get global event correlator instance."""
    global _correlator
    if _correlator is None:
        _correlator = EventCorrelator()
    return _correlator
