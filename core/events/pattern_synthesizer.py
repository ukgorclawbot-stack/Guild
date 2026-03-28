"""
Pattern Synthesizer - Extracts remediation patterns from incident groups

Synthesizes patterns based on:
- Root cause inference from correlated incidents
- Affected components and services
- Cascade paths and dependencies
- Metric patterns and thresholds

Phase 2B Tier 2 Track 2: Pattern extraction for Merlin
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Set
from enum import Enum
import uuid
import logging

logger = logging.getLogger(__name__)


class PatternType(str, Enum):
    """Types of remediation patterns."""

    RESOURCE_EXHAUSTION = "resource_exhaustion"
    CASCADING_FAILURE = "cascading_failure"
    LATENCY_SPIKE = "latency_spike"
    ERROR_RATE_INCREASE = "error_rate_increase"
    DEPENDENCY_FAILURE = "dependency_failure"
    REGIONAL_DEGRADATION = "regional_degradation"
    UNKNOWN = "unknown"


@dataclass
class RootCauseAnalysis:
    """Inferred root cause of incident pattern."""

    pattern_type: PatternType
    primary_service: str
    primary_metric: Optional[str]
    confidence: float  # 0.0 to 1.0
    description: str
    evidence: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "pattern_type": self.pattern_type.value,
            "primary_service": self.primary_service,
            "primary_metric": self.primary_metric,
            "confidence": self.confidence,
            "description": self.description,
            "evidence": self.evidence,
        }


@dataclass
class RemediationPattern:
    """Extracted remediation pattern for Merlin."""

    pattern_id: str
    pattern_type: PatternType
    incident_ids: List[str]
    affected_services: List[str]
    affected_components: List[str]
    cascade_path: List[str]  # Service sequence
    root_cause: RootCauseAnalysis
    severity: str  # critical, warning, info
    timestamp: datetime
    region: Optional[str] = None
    detection_latency_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "pattern_id": self.pattern_id,
            "pattern_type": self.pattern_type.value,
            "incident_ids": self.incident_ids,
            "affected_services": self.affected_services,
            "affected_components": self.affected_components,
            "cascade_path": self.cascade_path,
            "root_cause": self.root_cause.to_dict(),
            "severity": self.severity,
            "timestamp": self.timestamp.isoformat(),
            "region": self.region,
            "detection_latency_ms": self.detection_latency_ms,
        }

    def to_merlin_event(self) -> Dict[str, Any]:
        """Convert to Merlin incident.pattern.extract.v1 format."""
        return {
            "pattern_id": self.pattern_id,
            "incident_ids": self.incident_ids,
            "service": self.root_cause.primary_service,
            "region": self.region or "global",
            "root_cause": self.root_cause.description,
            "affected_components": self.affected_components,
            "cascade_path": self.cascade_path,
            "severity": self.severity,
            "timestamp": self.timestamp.isoformat(),
            "detection_latency_ms": self.detection_latency_ms,
        }


class PatternSynthesizer:
    """Synthesizes remediation patterns from incident groups.

    Uses heuristics to infer:
    - Root cause type
    - Affected components
    - Cascade paths
    - Remediation priority
    """

    def __init__(self):
        """Initialize pattern synthesizer."""
        self.patterns: Dict[str, RemediationPattern] = {}
        self.synthesis_count = 0

    def synthesize_pattern(
        self,
        incident_ids: List[str],
        affected_services: List[str],
        affected_regions: List[str],
        incident_details: Dict[str, Dict[str, Any]],
        timestamp: datetime,
    ) -> RemediationPattern:
        """Synthesize pattern from incident group.

        Args:
            incident_ids: List of related incident IDs
            affected_services: List of affected services
            affected_regions: List of affected regions
            incident_details: Dict mapping incident_id -> incident data
            timestamp: Pattern detection timestamp

        Returns:
            RemediationPattern object
        """
        pattern_id = str(uuid.uuid4())

        # Infer root cause
        root_cause = self._infer_root_cause(
            incident_ids, affected_services, incident_details
        )

        # Build cascade path
        cascade_path = self._build_cascade_path(incident_ids, incident_details)

        # Extract affected components
        affected_components = self._extract_affected_components(
            affected_services, incident_details
        )

        # Determine severity
        severity = self._determine_severity(incident_ids, incident_details)

        # Calculate detection latency
        detection_latency_ms = int(
            (
                timestamp
                - min(d.get("timestamp", timestamp) for d in incident_details.values())
            ).total_seconds()
            * 1000
        )

        pattern = RemediationPattern(
            pattern_id=pattern_id,
            pattern_type=root_cause.pattern_type,
            incident_ids=incident_ids,
            affected_services=affected_services,
            affected_components=affected_components,
            cascade_path=cascade_path,
            root_cause=root_cause,
            severity=severity,
            timestamp=timestamp,
            region=affected_regions[0] if affected_regions else None,
            detection_latency_ms=detection_latency_ms,
        )

        self.patterns[pattern_id] = pattern
        self.synthesis_count += 1

        return pattern

    def _infer_root_cause(
        self,
        incident_ids: List[str],
        affected_services: List[str],
        incident_details: Dict[str, Dict[str, Any]],
    ) -> RootCauseAnalysis:
        """Infer root cause from incident details.

        Args:
            incident_ids: List of incident IDs
            affected_services: List of affected services
            incident_details: Dict mapping incident_id -> details

        Returns:
            RootCauseAnalysis object
        """
        evidence = []
        metrics_involved = set()
        pattern_type = PatternType.UNKNOWN
        confidence = 0.5

        # Analyze incident details for patterns
        for incident_id in incident_ids:
            details = incident_details.get(incident_id, {})

            if "metric_name" in details:
                metrics_involved.add(details["metric_name"])
                evidence.append(f"Metric: {details['metric_name']}")

            if "anomaly_type" in details:
                evidence.append(f"Anomaly: {details['anomaly_type']}")

        # Pattern inference heuristics
        if "cpu_usage" in metrics_involved or "memory_usage" in metrics_involved:
            pattern_type = PatternType.RESOURCE_EXHAUSTION
            confidence = 0.85
        elif "latency" in " ".join(metrics_involved):
            pattern_type = PatternType.LATENCY_SPIKE
            confidence = 0.80
        elif "error_rate" in " ".join(metrics_involved):
            pattern_type = PatternType.ERROR_RATE_INCREASE
            confidence = 0.85
        elif len(affected_services) > 1:
            pattern_type = PatternType.CASCADING_FAILURE
            confidence = 0.75
        else:
            pattern_type = PatternType.UNKNOWN
            confidence = 0.5

        # Primary service is usually the first or most affected
        primary_service = affected_services[0] if affected_services else "unknown"
        primary_metric = list(metrics_involved)[0] if metrics_involved else None

        description = f"{pattern_type.value}: {primary_service} affected, {len(incident_ids)} incidents"
        if metrics_involved:
            description += f", metrics: {', '.join(list(metrics_involved)[:2])}"

        return RootCauseAnalysis(
            pattern_type=pattern_type,
            primary_service=primary_service,
            primary_metric=primary_metric,
            confidence=confidence,
            description=description,
            evidence=evidence,
        )

    def _build_cascade_path(
        self,
        incident_ids: List[str],
        incident_details: Dict[str, Dict[str, Any]],
    ) -> List[str]:
        """Build cascade path from incidents.

        Args:
            incident_ids: List of incident IDs
            incident_details: Dict mapping incident_id -> details

        Returns:
            List of services in cascade order
        """
        # Sort incidents by timestamp to establish cascade order
        sorted_incidents = sorted(
            incident_ids,
            key=lambda iid: incident_details.get(iid, {}).get(
                "timestamp", datetime.now(timezone.utc)
            ),
        )

        path = []
        for incident_id in sorted_incidents:
            details = incident_details.get(incident_id, {})
            if "service" in details:
                service = details["service"]
                if service not in path:
                    path.append(service)

        return path

    def _extract_affected_components(
        self,
        affected_services: List[str],
        incident_details: Dict[str, Dict[str, Any]],
    ) -> List[str]:
        """Extract list of affected components.

        Args:
            affected_services: List of affected services
            incident_details: Dict mapping incident_id -> details

        Returns:
            List of affected components
        """
        components = set()

        for details in incident_details.values():
            if "component" in details:
                components.add(details["component"])

        # If no explicit components, use service names
        if not components:
            components.update(affected_services)

        return list(components)

    def _determine_severity(
        self,
        incident_ids: List[str],
        incident_details: Dict[str, Dict[str, Any]],
    ) -> str:
        """Determine overall pattern severity.

        Args:
            incident_ids: List of incident IDs
            incident_details: Dict mapping incident_id -> details

        Returns:
            Severity: critical, warning, or info
        """
        # Check for critical incidents
        for incident_id in incident_ids:
            details = incident_details.get(incident_id, {})
            if details.get("severity") == "critical":
                return "critical"

        # Check incident count
        if len(incident_ids) >= 3:
            return "warning"

        # Default
        return "info"

    def get_pattern(self, pattern_id: str) -> Optional[RemediationPattern]:
        """Get pattern by ID.

        Args:
            pattern_id: Pattern ID

        Returns:
            RemediationPattern or None
        """
        return self.patterns.get(pattern_id)

    def get_patterns(
        self, pattern_type: Optional[PatternType] = None
    ) -> List[RemediationPattern]:
        """Get patterns, optionally filtered by type.

        Args:
            pattern_type: Optional pattern type filter

        Returns:
            List of RemediationPattern objects
        """
        result = []

        for pattern in self.patterns.values():
            if pattern_type and pattern.pattern_type != pattern_type:
                continue
            result.append(pattern)

        return result

    def get_stats(self) -> Dict[str, Any]:
        """Get synthesizer statistics.

        Returns:
            Dictionary with stats
        """
        patterns_by_type = {}
        for pattern in self.patterns.values():
            ptype = pattern.pattern_type.value
            patterns_by_type[ptype] = patterns_by_type.get(ptype, 0) + 1

        return {
            "total_patterns": len(self.patterns),
            "total_syntheses": self.synthesis_count,
            "patterns_by_type": patterns_by_type,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }


# Global singleton
_synthesizer: Optional[PatternSynthesizer] = None


def get_pattern_synthesizer() -> PatternSynthesizer:
    """Get global pattern synthesizer instance."""
    global _synthesizer
    if _synthesizer is None:
        _synthesizer = PatternSynthesizer()
    return _synthesizer
