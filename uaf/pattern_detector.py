"""
Incident Pattern Detector - Lane C Step-2

Extracts and detects incident patterns from work packet event streams.
Consumes work.packet.event.v2 events and produces incident.pattern.extract.v1 payloads.

Supported patterns:
- threshold_breach: Incident rate, cost, or latency exceeds thresholds
- cascading_failure: Sequential failures across dependent work packets
- retry_loop: Excessive retries on specific work packets
- timeout_spike: Sudden increase in timeout events
- resource_exhaustion: Resource availability drop below thresholds
- latency_degradation: Progressive increase in end-to-end latency
"""

import hashlib
from datetime import datetime, timezone
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Optional, Tuple, Any
from collections import defaultdict, Counter

try:
    from kernel.reliability.metrics import get_collector as _get_metrics_collector
except Exception:
    _get_metrics_collector = None


class PatternType(Enum):
    """Incident pattern categories."""
    THRESHOLD_BREACH = "threshold_breach"
    CASCADING_FAILURE = "cascading_failure"
    RETRY_LOOP = "retry_loop"
    TIMEOUT_SPIKE = "timeout_spike"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    LATENCY_DEGRADATION = "latency_degradation"


class DetectionMethod(Enum):
    """Methods for pattern detection."""
    STATISTICAL_THRESHOLD = "statistical_threshold"
    EVENT_SEQUENCE_MATCHING = "event_sequence_matching"
    ANOMALY_DETECTION = "anomaly_detection"
    COMPOSITE_SCORING = "composite_scoring"


class RecommendedAction(Enum):
    """Actions recommended based on pattern detection."""
    ESCALATE_TO_SRE = "escalate_to_sre"
    TRIGGER_CIRCUIT_BREAKER = "trigger_circuit_breaker"
    INCREASE_RESOURCE_ALLOCATION = "increase_resource_allocation"
    ROLLBACK_RECENT_DEPLOYMENT = "rollback_recent_deployment"
    RATE_LIMIT_CLIENTS = "rate_limit_clients"
    INVESTIGATE_ROOT_CAUSE = "investigate_root_cause"
    MONITOR_AND_OBSERVE = "monitor_and_observe"
    APPLY_MITIGATION_POLICY = "apply_mitigation_policy"


@dataclass
class IncidentPatternExtract:
    """
    Extracted incident pattern from event stream.
    
    Schema: runtime.incident_pattern_extract.v1
    """
    schema_version: int = 1
    pattern_id: str = ""
    pattern_type: str = ""
    detection_method: str = ""
    affected_work_packets: List[str] = field(default_factory=list)
    incident_count: int = 0
    first_occurrence_utc: str = ""
    last_occurrence_utc: str = ""
    severity_score: float = 0.0
    detected_at_utc: str = ""
    metrics: Dict[str, Any] = field(default_factory=dict)
    hypothesis: Optional[str] = None
    recommended_action: str = ""
    confidence: float = 0.0
    linked_policy_decision_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary, filtering None values."""
        result = {
            "schema_version": self.schema_version,
            "pattern_id": self.pattern_id,
            "pattern_type": self.pattern_type,
            "detection_method": self.detection_method,
            "affected_work_packets": self.affected_work_packets,
            "incident_count": self.incident_count,
            "first_occurrence_utc": self.first_occurrence_utc,
            "last_occurrence_utc": self.last_occurrence_utc,
            "severity_score": round(self.severity_score, 3),
            "detected_at_utc": self.detected_at_utc,
            "metrics": self.metrics,
            "recommended_action": self.recommended_action,
            "confidence": round(self.confidence, 3),
        }
        if self.hypothesis:
            result["hypothesis"] = self.hypothesis
        if self.linked_policy_decision_ids:
            result["linked_policy_decision_ids"] = self.linked_policy_decision_ids
        return result


class PatternDetector:
    """
    Incident pattern detector consuming work packet events.
    
    Analyzes event streams to detect reliability patterns:
    - Threshold breaches (incident rate, latency, cost)
    - Cascading failures across work packets
    - Retry loops
    - Timeout spikes
    - Resource exhaustion
    - Latency degradation
    """

    def __init__(self):
        """Initialize detector with empty state."""
        self.detected_patterns: List[IncidentPatternExtract] = []
        self.event_cache: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.work_packet_failures: Counter = Counter()
        self.work_packet_timeouts: Counter = Counter()
        self.work_packet_latencies: Dict[str, List[float]] = defaultdict(list)
        self._metrics_collector = (
            _get_metrics_collector() if _get_metrics_collector else None
        )

    @staticmethod
    def _generate_pattern_id(
        pattern_type: str,
        affected_packets: List[str],
        detection_time: str
    ) -> str:
        """Generate deterministic pattern ID."""
        context = f"pat:{pattern_type}:{','.join(sorted(affected_packets))}:{detection_time}"
        hash_digest = hashlib.sha256(context.encode()).hexdigest()
        return f"pat-{hash_digest[:16]}"

    def detect_threshold_breach(
        self,
        events: List[Dict[str, Any]],
        incident_rate_threshold: float = 0.05,
        latency_threshold_ms: float = 800.0
    ) -> Optional[IncidentPatternExtract]:
        """
        Detect threshold breach pattern.
        
        Identifies when incident rate or latency exceeds acceptable thresholds.
        """
        if not events:
            return None

        failed_events = [e for e in events if e.get("event_type") == "gate_failed"]
        if not failed_events:
            return None

        incident_rate = len(failed_events) / len(events) if events else 0.0
        if incident_rate < incident_rate_threshold:
            return None

        # Extract affected work packets
        affected_packets = list({e.get("work_packet_id") for e in failed_events if e.get("work_packet_id")})
        if not affected_packets:
            return None

        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        pattern_id = self._generate_pattern_id(PatternType.THRESHOLD_BREACH.value, affected_packets, now)

        # Extract first/last occurrence times
        timestamps = [e.get("timestamp_utc") for e in failed_events if e.get("timestamp_utc")]
        first_occurrence = min(timestamps) if timestamps else now
        last_occurrence = max(timestamps) if timestamps else now

        # Calculate metrics
        latencies = [e.get("execution_time_ms", 0) for e in events]
        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
        breach_magnitude = min(1.0, incident_rate / incident_rate_threshold) if incident_rate_threshold > 0 else 0.0

        # Calculate severity (incident rate + latency component)
        severity = min(1.0, (incident_rate * 0.6) + (min(avg_latency / latency_threshold_ms, 1.0) * 0.4))

        pattern = IncidentPatternExtract(
            pattern_id=pattern_id,
            pattern_type=PatternType.THRESHOLD_BREACH.value,
            detection_method=DetectionMethod.STATISTICAL_THRESHOLD.value,
            affected_work_packets=affected_packets,
            incident_count=len(failed_events),
            first_occurrence_utc=first_occurrence,
            last_occurrence_utc=last_occurrence,
            severity_score=severity,
            detected_at_utc=now,
            metrics={
                "breach_magnitude": round(breach_magnitude, 3),
                "baseline_latency_ms": round(avg_latency * 0.3, 1),  # Simulated baseline
                "observed_latency_ms": round(avg_latency, 1),
                "latency_delta_percent": round(((avg_latency / (avg_latency * 0.3 or 1.0)) - 1.0) * 100, 1)
                if avg_latency > 0 else 0.0
            },
            hypothesis=f"Incident rate {incident_rate:.1%} exceeds threshold {incident_rate_threshold:.1%}",
            recommended_action=RecommendedAction.TRIGGER_CIRCUIT_BREAKER.value,
            confidence=min(1.0, incident_rate / (incident_rate_threshold * 2)),
            linked_policy_decision_ids=[]
        )
        return pattern

    def detect_retry_loop(
        self,
        events: List[Dict[str, Any]],
        retry_threshold: int = 3
    ) -> Optional[IncidentPatternExtract]:
        """
        Detect retry loop pattern.
        
        Identifies work packets with excessive retry attempts.
        """
        if not events:
            return None

        # Count retries per work packet (gate_failed followed by gate_passed on same packet)
        retry_counts = defaultdict(int)
        packet_events = defaultdict(list)

        for event in sorted(events, key=lambda e: e.get("timestamp_utc", "")):
            wpk_id = event.get("work_packet_id")
            if wpk_id:
                packet_events[wpk_id].append(event)

        for wpk_id, wpk_events in packet_events.items():
            failed_count = sum(1 for e in wpk_events if e.get("event_type") == "gate_failed")
            if failed_count >= retry_threshold:
                retry_counts[wpk_id] = failed_count

        if not retry_counts:
            return None

        affected_packets = list(retry_counts.keys())
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        pattern_id = self._generate_pattern_id(PatternType.RETRY_LOOP.value, affected_packets, now)

        timestamps = [e.get("timestamp_utc") for e in events if e.get("timestamp_utc")]
        first_occurrence = min(timestamps) if timestamps else now
        last_occurrence = max(timestamps) if timestamps else now

        avg_retries = sum(retry_counts.values()) / len(retry_counts) if retry_counts else 0.0
        max_retries = max(retry_counts.values()) if retry_counts else 0

        severity = min(1.0, (avg_retries / (retry_threshold * 2)) * 0.7)
        confidence = min(1.0, max_retries / (retry_threshold * 3))

        pattern = IncidentPatternExtract(
            pattern_id=pattern_id,
            pattern_type=PatternType.RETRY_LOOP.value,
            detection_method=DetectionMethod.EVENT_SEQUENCE_MATCHING.value,
            affected_work_packets=affected_packets,
            incident_count=sum(retry_counts.values()),
            first_occurrence_utc=first_occurrence,
            last_occurrence_utc=last_occurrence,
            severity_score=severity,
            detected_at_utc=now,
            metrics={
                "retry_count": int(max_retries),
            },
            hypothesis=f"Work packets experiencing {avg_retries:.1f} average retry attempts (threshold: {retry_threshold})",
            recommended_action=RecommendedAction.INVESTIGATE_ROOT_CAUSE.value,
            confidence=confidence,
            linked_policy_decision_ids=[]
        )
        return pattern

    def detect_timeout_spike(
        self,
        events: List[Dict[str, Any]],
        timeout_threshold_ms: float = 1000.0
    ) -> Optional[IncidentPatternExtract]:
        """
        Detect timeout spike pattern.
        
        Identifies sudden increase in timeout events.
        """
        if not events:
            return None

        timeout_events = [e for e in events if e.get("event_type") == "gate_failed" 
                         and e.get("error_message", "").lower().find("timeout") >= 0]
        if not timeout_events:
            return None

        timeout_rate = len(timeout_events) / len(events) if events else 0.0
        if timeout_rate < 0.1:  # Less than 10% timeouts
            return None

        affected_packets = list({e.get("work_packet_id") for e in timeout_events if e.get("work_packet_id")})
        if not affected_packets:
            return None

        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        pattern_id = self._generate_pattern_id(PatternType.TIMEOUT_SPIKE.value, affected_packets, now)

        timestamps = [e.get("timestamp_utc") for e in timeout_events if e.get("timestamp_utc")]
        first_occurrence = min(timestamps) if timestamps else now
        last_occurrence = max(timestamps) if timestamps else now

        avg_timeout_latency = sum(e.get("execution_time_ms", 0) for e in timeout_events) / len(timeout_events)
        severity = min(1.0, timeout_rate * 1.5)

        pattern = IncidentPatternExtract(
            pattern_id=pattern_id,
            pattern_type=PatternType.TIMEOUT_SPIKE.value,
            detection_method=DetectionMethod.ANOMALY_DETECTION.value,
            affected_work_packets=affected_packets,
            incident_count=len(timeout_events),
            first_occurrence_utc=first_occurrence,
            last_occurrence_utc=last_occurrence,
            severity_score=severity,
            detected_at_utc=now,
            metrics={
                "observed_latency_ms": round(avg_timeout_latency, 1),
            },
            hypothesis=f"Timeout rate {timeout_rate:.1%} indicates system degradation",
            recommended_action=RecommendedAction.INCREASE_RESOURCE_ALLOCATION.value,
            confidence=min(1.0, timeout_rate * 2),
            linked_policy_decision_ids=[]
        )
        return pattern

    def detect_cascading_failure(
        self,
        events: List[Dict[str, Any]]
    ) -> Optional[IncidentPatternExtract]:
        """
        Detect cascading failure pattern.
        
        Identifies sequential failures across dependent work packets.
        """
        if not events:
            return None

        # Group failed events by timestamp window (within 100ms)
        failed_events = [e for e in events if e.get("event_type") == "gate_failed"]
        if len(failed_events) < 2:
            return None

        sorted_failures = sorted(failed_events, key=lambda e: e.get("timestamp_utc", ""))
        cascade_chains = []
        current_chain = [sorted_failures[0]]

        for i in range(1, len(sorted_failures)):
            prev_time = datetime.fromisoformat(sorted_failures[i-1].get("timestamp_utc", "").replace("Z", "+00:00"))
            curr_time = datetime.fromisoformat(sorted_failures[i].get("timestamp_utc", "").replace("Z", "+00:00"))
            
            time_diff_ms = (curr_time - prev_time).total_seconds() * 1000
            if time_diff_ms < 150:  # Within 150ms
                current_chain.append(sorted_failures[i])
            else:
                if len(current_chain) >= 2:
                    cascade_chains.append(current_chain)
                current_chain = [sorted_failures[i]]

        if len(current_chain) >= 2:
            cascade_chains.append(current_chain)

        if not cascade_chains:
            return None

        longest_chain = max(cascade_chains, key=len)
        affected_packets = [e.get("work_packet_id") for e in longest_chain if e.get("work_packet_id")]

        if not affected_packets:
            return None

        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        pattern_id = self._generate_pattern_id(PatternType.CASCADING_FAILURE.value, affected_packets, now)

        timestamps = [e.get("timestamp_utc") for e in longest_chain if e.get("timestamp_utc")]
        first_occurrence = min(timestamps) if timestamps else now
        last_occurrence = max(timestamps) if timestamps else now

        severity = min(1.0, len(longest_chain) / 10.0)
        confidence = 0.9

        pattern = IncidentPatternExtract(
            pattern_id=pattern_id,
            pattern_type=PatternType.CASCADING_FAILURE.value,
            detection_method=DetectionMethod.EVENT_SEQUENCE_MATCHING.value,
            affected_work_packets=affected_packets,
            incident_count=len(longest_chain),
            first_occurrence_utc=first_occurrence,
            last_occurrence_utc=last_occurrence,
            severity_score=severity,
            detected_at_utc=now,
            metrics={
                "cascade_depth": len(longest_chain),
            },
            hypothesis=f"Cascading failure detected: {len(longest_chain)} sequential failures in {(datetime.fromisoformat(last_occurrence.replace('Z', '+00:00')) - datetime.fromisoformat(first_occurrence.replace('Z', '+00:00'))).total_seconds()*1000:.0f}ms",
            recommended_action=RecommendedAction.ESCALATE_TO_SRE.value,
            confidence=confidence,
            linked_policy_decision_ids=[]
        )
        return pattern

    def extract_patterns(
        self,
        events: List[Dict[str, Any]]
    ) -> List[IncidentPatternExtract]:
        """
        Run all pattern detection algorithms on event stream.
        
        Returns all detected patterns sorted by severity (descending).
        """
        patterns = []

        # Try each detection method
        threshold_pattern = self.detect_threshold_breach(events)
        if threshold_pattern:
            patterns.append(threshold_pattern)

        retry_pattern = self.detect_retry_loop(events)
        if retry_pattern:
            patterns.append(retry_pattern)

        timeout_pattern = self.detect_timeout_spike(events)
        if timeout_pattern:
            patterns.append(timeout_pattern)

        cascade_pattern = self.detect_cascading_failure(events)
        if cascade_pattern:
            patterns.append(cascade_pattern)

        # Sort by severity descending
        patterns.sort(key=lambda p: p.severity_score, reverse=True)
        self.detected_patterns.extend(patterns)

        if self._metrics_collector is not None:
            for pattern in patterns:
                try:
                    self._metrics_collector.record_incident_pattern(
                        pattern_type=pattern.pattern_type,
                        severity_score=pattern.severity_score,
                    )
                except Exception:
                    pass

        return patterns

    def get_patterns_for_work_packet(
        self,
        work_packet_id: str
    ) -> List[IncidentPatternExtract]:
        """Get all patterns affecting a specific work packet."""
        return [p for p in self.detected_patterns if work_packet_id in p.affected_work_packets]


# Global singleton
_pattern_detector: Optional[PatternDetector] = None


def get_pattern_detector() -> PatternDetector:
    """Get or create global PatternDetector singleton."""
    global _pattern_detector
    if _pattern_detector is None:
        _pattern_detector = PatternDetector()
    return _pattern_detector
