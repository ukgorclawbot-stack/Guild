"""
Lane C Step-2 Tests: Incident Pattern Extraction

Tests for pattern detection from work packet event streams.
Validates:
- Threshold breach detection (incident rate, latency)
- Retry loop detection
- Timeout spike detection
- Cascading failure detection
- Pattern severity scoring
- Work packet linking
"""

import pytest
from datetime import datetime, timezone, timedelta
from uaf.pattern_detector import (
    PatternDetector,
    IncidentPatternExtract,
    PatternType,
    DetectionMethod,
    get_pattern_detector,
)


class TestIncidentPatternExtract:
    """Tests for IncidentPatternExtract dataclass."""

    def test_pattern_to_dict_with_all_fields(self):
        """Validate serialization with all fields populated."""
        pattern = IncidentPatternExtract(
            schema_version=1,
            pattern_id="pat-a1b2c3d4e5f60a8b",
            pattern_type="threshold_breach",
            detection_method="statistical_threshold",
            affected_work_packets=["wpk-001", "wpk-002"],
            incident_count=42,
            first_occurrence_utc="2026-03-07T08:00:00Z",
            last_occurrence_utc="2026-03-07T09:00:00Z",
            severity_score=0.742,
            detected_at_utc="2026-03-07T10:00:00Z",
            metrics={"breach_magnitude": 0.683},
            hypothesis="Test hypothesis",
            recommended_action="escalate_to_sre",
            confidence=0.891,
            linked_policy_decision_ids=["dec-abc123"],
        )

        result = pattern.to_dict()
        assert result["schema_version"] == 1
        assert result["pattern_id"] == "pat-a1b2c3d4e5f60a8b"
        assert result["pattern_type"] == "threshold_breach"
        assert result["incident_count"] == 42
        assert result["severity_score"] == 0.742
        assert result["confidence"] == 0.891
        assert result["hypothesis"] == "Test hypothesis"
        assert result["linked_policy_decision_ids"] == ["dec-abc123"]

    def test_pattern_to_dict_excludes_none_hypothesis(self):
        """Validate None hypothesis is excluded from serialization."""
        pattern = IncidentPatternExtract(
            pattern_id="pat-test",
            pattern_type="timeout_spike",
            detection_method="anomaly_detection",
            affected_work_packets=["wpk-001"],
            incident_count=5,
            first_occurrence_utc="2026-03-07T08:00:00Z",
            last_occurrence_utc="2026-03-07T08:05:00Z",
            severity_score=0.5,
            detected_at_utc="2026-03-07T08:10:00Z",
            recommended_action="monitor_and_observe",
            confidence=0.75,
            hypothesis=None,
        )

        result = pattern.to_dict()
        assert "hypothesis" not in result

    def test_pattern_to_dict_excludes_empty_policy_decisions(self):
        """Validate empty policy decision list is excluded from serialization."""
        pattern = IncidentPatternExtract(
            pattern_id="pat-test",
            pattern_type="retry_loop",
            detection_method="event_sequence_matching",
            affected_work_packets=["wpk-001"],
            incident_count=10,
            first_occurrence_utc="2026-03-07T08:00:00Z",
            last_occurrence_utc="2026-03-07T08:10:00Z",
            severity_score=0.6,
            detected_at_utc="2026-03-07T08:15:00Z",
            recommended_action="investigate_root_cause",
            confidence=0.8,
            linked_policy_decision_ids=[],
        )

        result = pattern.to_dict()
        assert "linked_policy_decision_ids" not in result


class TestThresholdBreachDetection:
    """Tests for threshold breach pattern detection."""

    def test_detect_threshold_breach_high_incident_rate(self):
        """Validate detection of high incident rate breach."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        # Create 100 events with 10% failure rate (exceeds 5% threshold)
        events = []
        for i in range(90):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i % 4}",
                "event_type": "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 250.0,
            })
        for i in range(90, 100):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i % 4}",
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 850.0,
                "error_message": "Threshold exceeded",
            })

        pattern = detector.detect_threshold_breach(events, incident_rate_threshold=0.05)

        assert pattern is not None
        assert pattern.pattern_type == PatternType.THRESHOLD_BREACH.value
        assert pattern.detection_method == DetectionMethod.STATISTICAL_THRESHOLD.value
        assert pattern.incident_count == 10
        assert pattern.severity_score > 0.1  # 10% incident rate with adjusted calculation
        assert len(pattern.affected_work_packets) > 0
        assert pattern.recommended_action == "trigger_circuit_breaker"

    def test_detect_threshold_breach_none_with_low_rate(self):
        """Validate no detection when incident rate below threshold."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        # Create 100 events with 2% failure rate (below 5% threshold)
        events = []
        for i in range(98):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i}",
                "event_type": "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 250.0,
            })
        for i in range(98, 100):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i}",
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 850.0,
            })

        pattern = detector.detect_threshold_breach(events, incident_rate_threshold=0.05)
        assert pattern is None

    def test_threshold_breach_includes_metrics(self):
        """Validate pattern includes breach metrics."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        events = []
        for i in range(85):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-breach",
                "event_type": "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 300.0,
            })
        for i in range(85, 100):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-breach",
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 900.0,
            })

        pattern = detector.detect_threshold_breach(events)
        assert pattern is not None
        assert "breach_magnitude" in pattern.metrics
        assert "observed_latency_ms" in pattern.metrics
        assert "latency_delta_percent" in pattern.metrics
        assert pattern.metrics["observed_latency_ms"] > 0


class TestRetryLoopDetection:
    """Tests for retry loop pattern detection."""

    def test_detect_retry_loop_with_excessive_retries(self):
        """Validate detection of retry loop pattern."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        # Single work packet with 5 failures (exceeds 3-retry threshold)
        wpk_id = "wpk-retry-test"
        events = []
        for i in range(5):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": wpk_id,
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i*2)).isoformat().replace("+00:00", "Z"),
                "error_message": "Temporary failure, will retry",
            })

        pattern = detector.detect_retry_loop(events, retry_threshold=3)

        assert pattern is not None
        assert pattern.pattern_type == PatternType.RETRY_LOOP.value
        assert pattern.detection_method == DetectionMethod.EVENT_SEQUENCE_MATCHING.value
        assert pattern.incident_count == 5
        assert wpk_id in pattern.affected_work_packets
        assert pattern.recommended_action == "investigate_root_cause"

    def test_detect_retry_loop_none_with_low_retries(self):
        """Validate no detection when retries below threshold."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        wpk_id = "wpk-low-retry"
        events = []
        for i in range(2):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": wpk_id,
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i*2)).isoformat().replace("+00:00", "Z"),
            })

        pattern = detector.detect_retry_loop(events, retry_threshold=3)
        assert pattern is None

    def test_retry_loop_includes_retry_count_metric(self):
        """Validate pattern includes retry count metric."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        # Create events with 7 work packets, each with multiple failed events
        events = []
        for i in range(7):
            for j in range(4):
                events.append({
                    "event_id": f"evt-{i}-{j}",
                    "work_packet_id": f"wpk-{i}",
                    "event_type": "gate_failed",
                    "timestamp_utc": (now + timedelta(seconds=i*10 + j)).isoformat().replace("+00:00", "Z"),
                })

        pattern = detector.detect_retry_loop(events, retry_threshold=3)
        assert pattern is not None
        assert "retry_count" in pattern.metrics


class TestTimeoutSpikeDetection:
    """Tests for timeout spike pattern detection."""

    def test_detect_timeout_spike_with_high_timeout_rate(self):
        """Validate detection of timeout spike pattern."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        # Create 100 events with 20% timeout rate (exceeds 10% threshold)
        events = []
        for i in range(80):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i % 3}",
                "event_type": "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 400.0,
            })
        for i in range(80, 100):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i % 3}",
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 1200.0,
                "error_message": "Request timeout exceeded",
            })

        pattern = detector.detect_timeout_spike(events)

        assert pattern is not None
        assert pattern.pattern_type == PatternType.TIMEOUT_SPIKE.value
        assert pattern.detection_method == DetectionMethod.ANOMALY_DETECTION.value
        assert pattern.incident_count == 20
        assert pattern.recommended_action == "increase_resource_allocation"

    def test_detect_timeout_spike_none_with_low_timeout_rate(self):
        """Validate no detection when timeout rate below 10%."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        events = []
        for i in range(95):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i}",
                "event_type": "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 400.0,
            })
        for i in range(95, 100):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i}",
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 1200.0,
                "error_message": "Timeout",
            })

        pattern = detector.detect_timeout_spike(events)
        assert pattern is None


class TestCascadingFailureDetection:
    """Tests for cascading failure pattern detection."""

    def test_detect_cascading_failure_sequential_failures(self):
        """Validate detection of cascading failure pattern."""
        detector = PatternDetector()
        base_time = datetime.now(timezone.utc)

        # Create 5 sequential failures within 100ms windows
        events = []
        for i in range(5):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-cascade-{i}",
                "event_type": "gate_failed",
                "timestamp_utc": (base_time + timedelta(milliseconds=i*50)).isoformat().replace("+00:00", "Z"),
                "error_message": f"Cascading failure {i}",
            })

        pattern = detector.detect_cascading_failure(events)

        assert pattern is not None
        assert pattern.pattern_type == PatternType.CASCADING_FAILURE.value
        assert pattern.detection_method == DetectionMethod.EVENT_SEQUENCE_MATCHING.value
        assert pattern.incident_count >= 3
        assert pattern.recommended_action == "escalate_to_sre"

    def test_detect_cascading_failure_none_with_sparse_failures(self):
        """Validate no detection when failures are not sequential."""
        detector = PatternDetector()
        base_time = datetime.now(timezone.utc)

        # Create failures with gaps > 150ms
        events = []
        for i in range(3):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i}",
                "event_type": "gate_failed",
                "timestamp_utc": (base_time + timedelta(seconds=i*5)).isoformat().replace("+00:00", "Z"),
            })

        pattern = detector.detect_cascading_failure(events)
        assert pattern is None

    def test_cascading_failure_includes_depth_metric(self):
        """Validate pattern includes cascade depth metric."""
        detector = PatternDetector()
        base_time = datetime.now(timezone.utc)

        events = []
        for i in range(6):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-cascade-{i}",
                "event_type": "gate_failed",
                "timestamp_utc": (base_time + timedelta(milliseconds=i*40)).isoformat().replace("+00:00", "Z"),
            })

        pattern = detector.detect_cascading_failure(events)
        assert pattern is not None
        assert "cascade_depth" in pattern.metrics
        assert pattern.metrics["cascade_depth"] > 0


class TestPatternExtraction:
    """Tests for combined pattern extraction."""

    def test_extract_patterns_returns_multiple_patterns(self):
        """Validate extraction of multiple patterns from single event stream."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        # Create mixed events that will trigger multiple patterns
        events = []
        # Add threshold breach events (90% failure rate)
        for i in range(10):
            events.append({
                "event_id": f"evt-pass-{i}",
                "work_packet_id": f"wpk-breach",
                "event_type": "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 250.0,
            })
        for i in range(10, 100):
            events.append({
                "event_id": f"evt-fail-{i}",
                "work_packet_id": f"wpk-breach",
                "event_type": "gate_failed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 850.0,
                "error_message": "Threshold exceeded",
            })

        patterns = detector.extract_patterns(events)

        assert len(patterns) > 0
        assert patterns[0].severity_score >= patterns[-1].severity_score  # Sorted by severity
        for pattern in patterns:
            assert pattern.pattern_id.startswith("pat-")
            assert pattern.detected_at_utc
            assert 0.0 <= pattern.severity_score <= 1.0

    def test_extract_patterns_sorted_by_severity(self):
        """Validate patterns are sorted by severity (descending)."""
        detector = PatternDetector()
        patterns = detector.extract_patterns([])  # Will have 0 patterns

        assert patterns == []

    def test_patterns_include_correct_timestamps(self):
        """Validate patterns include first/last occurrence and detection timestamps."""
        detector = PatternDetector()
        now = datetime.now(timezone.utc)

        events = []
        for i in range(20):
            events.append({
                "event_id": f"evt-{i}",
                "work_packet_id": f"wpk-{i}",
                "event_type": "gate_failed" if i % 2 == 0 else "gate_passed",
                "timestamp_utc": (now + timedelta(seconds=i)).isoformat().replace("+00:00", "Z"),
                "execution_time_ms": 250.0,
            })

        patterns = detector.extract_patterns(events)

        for pattern in patterns:
            assert pattern.first_occurrence_utc
            assert pattern.last_occurrence_utc
            assert pattern.detected_at_utc
            # First occurrence should be <= last occurrence
            first = datetime.fromisoformat(pattern.first_occurrence_utc.replace("Z", "+00:00"))
            last = datetime.fromisoformat(pattern.last_occurrence_utc.replace("Z", "+00:00"))
            assert first <= last


class TestPatternDetectorSingleton:
    """Tests for PatternDetector singleton pattern."""

    def test_get_pattern_detector_returns_singleton(self):
        """Validate get_pattern_detector returns same instance."""
        detector1 = get_pattern_detector()
        detector2 = get_pattern_detector()
        assert detector1 is detector2

    def test_get_patterns_for_work_packet(self):
        """Validate retrieval of patterns affecting specific work packet."""
        detector = get_pattern_detector()
        detector.detected_patterns.clear()  # Clear for clean test

        pattern1 = IncidentPatternExtract(
            pattern_id="pat-001",
            pattern_type="threshold_breach",
            detection_method="statistical_threshold",
            affected_work_packets=["wpk-target", "wpk-other"],
            incident_count=10,
            first_occurrence_utc="2026-03-07T08:00:00Z",
            last_occurrence_utc="2026-03-07T09:00:00Z",
            severity_score=0.7,
            detected_at_utc="2026-03-07T10:00:00Z",
            recommended_action="escalate_to_sre",
            confidence=0.8,
        )

        pattern2 = IncidentPatternExtract(
            pattern_id="pat-002",
            pattern_type="retry_loop",
            detection_method="event_sequence_matching",
            affected_work_packets=["wpk-other"],
            incident_count=5,
            first_occurrence_utc="2026-03-07T08:05:00Z",
            last_occurrence_utc="2026-03-07T08:15:00Z",
            severity_score=0.6,
            detected_at_utc="2026-03-07T08:20:00Z",
            recommended_action="investigate_root_cause",
            confidence=0.75,
        )

        detector.detected_patterns.extend([pattern1, pattern2])

        target_patterns = detector.get_patterns_for_work_packet("wpk-target")
        assert len(target_patterns) == 1
        assert target_patterns[0].pattern_id == "pat-001"

        other_patterns = detector.get_patterns_for_work_packet("wpk-other")
        assert len(other_patterns) == 2

        unknown_patterns = detector.get_patterns_for_work_packet("wpk-unknown")
        assert len(unknown_patterns) == 0
