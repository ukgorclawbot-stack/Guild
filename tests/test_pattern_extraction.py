"""
Tests for Pattern Extraction Engine

Comprehensive test suite for event correlation and pattern synthesis.
Tests: Event correlator, pattern synthesizer, Merlin contract compliance.
"""

import pytest
from datetime import datetime, timezone, timedelta
from core.events.event_correlator import (
    EventCorrelator,
    IncidentReference,
    CorrelationLink,
    IncidentGroup,
    CorrelationType,
    get_event_correlator,
)
from core.events.pattern_synthesizer import (
    PatternSynthesizer,
    RemediationPattern,
    RootCauseAnalysis,
    PatternType,
    get_pattern_synthesizer,
)


class TestIncidentReference:
    """Test IncidentReference dataclass."""

    def test_incident_reference_creation(self):
        """Test creating incident reference."""
        timestamp = datetime.now(timezone.utc)
        incident = IncidentReference(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
            metric_name="cpu_usage",
            anomaly_id="anomaly_001",
        )

        assert incident.incident_id == "incident_001"
        assert incident.service == "api-server"
        assert incident.region == "us-west"

    def test_incident_reference_to_dict(self):
        """Test incident reference serialization."""
        timestamp = datetime.now(timezone.utc)
        incident = IncidentReference(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        result = incident.to_dict()
        assert result["incident_id"] == "incident_001"
        assert result["service"] == "api-server"
        assert "timestamp" in result


class TestEventCorrelator:
    """Test event correlation engine."""

    def test_correlator_initialization(self):
        """Test correlator initialization."""
        correlator = EventCorrelator()

        assert len(correlator.incidents) == 0
        assert len(correlator.groups) == 0
        assert correlator.correlation_count == 0

    def test_add_single_incident(self):
        """Test adding single incident creates group."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)
        group = correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        assert group is not None
        assert len(group.incidents) == 1
        assert group.incidents[0].incident_id == "incident_001"

    def test_same_service_correlation(self):
        """Test SAME_SERVICE correlation."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add first incident
        group1 = correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        # Add second incident same service, within temporal window
        group2 = correlator.add_incident(
            incident_id="incident_002",
            service="api-server",
            region="us-west",
            timestamp=timestamp + timedelta(minutes=2),
            severity="warning",
        )

        # Should be same group (correlated)
        assert group1.group_id == group2.group_id
        assert len(group1.incidents) == 2

    def test_same_region_correlation(self):
        """Test SAME_REGION correlation."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add first incident
        group1 = correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        # Add second incident different service, same region
        group2 = correlator.add_incident(
            incident_id="incident_002",
            service="database",
            region="us-west",
            timestamp=timestamp + timedelta(minutes=2),
            severity="warning",
        )

        # Should be same group
        assert group1.group_id == group2.group_id
        assert len(group1.incidents) == 2

    def test_cascade_correlation(self):
        """Test CASCADE correlation (different services)."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add database incident first
        group1 = correlator.add_incident(
            incident_id="incident_001",
            service="database",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        # Add api incident after (potential cascade)
        group2 = correlator.add_incident(
            incident_id="incident_002",
            service="api-server",
            region="us-west",
            timestamp=timestamp + timedelta(minutes=3),
            severity="critical",
        )

        # Should be correlated (cascade)
        assert group1.group_id == group2.group_id
        # Check cascade link exists
        cascade_links = [
            l for l in group1.links if l.correlation_type == CorrelationType.CASCADE
        ]
        assert len(cascade_links) > 0

    def test_temporal_correlation(self):
        """Test TEMPORAL correlation (very close in time)."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add first incident
        group1 = correlator.add_incident(
            incident_id="incident_001",
            service="service-a",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        # Add second incident very close in time
        group2 = correlator.add_incident(
            incident_id="incident_002",
            service="service-b",
            region="eu-west",
            timestamp=timestamp + timedelta(seconds=30),
            severity="critical",
        )

        # Should be correlated (temporal)
        assert group1.group_id == group2.group_id

    def test_metric_related_correlation(self):
        """Test METRIC_RELATED correlation."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add first incident with metric
        group1 = correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
            metric_name="cpu_usage",
        )

        # Add second incident same metric
        group2 = correlator.add_incident(
            incident_id="incident_002",
            service="api-server",
            region="us-west",
            timestamp=timestamp + timedelta(minutes=3),
            severity="warning",
            metric_name="cpu_usage",
        )

        # Should be correlated
        assert group1.group_id == group2.group_id

    def test_no_correlation_far_apart(self):
        """Test incidents far apart don't correlate."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add first incident
        group1 = correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        # Add incident far apart in time
        group2 = correlator.add_incident(
            incident_id="incident_002",
            service="api-server",
            region="us-west",
            timestamp=timestamp + timedelta(minutes=20),  # Outside temporal window
            severity="warning",
        )

        # Should be different groups
        assert group1.group_id != group2.group_id

    def test_get_group(self):
        """Test retrieving group by ID."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)
        group = correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        retrieved = correlator.get_group(group.group_id)
        assert retrieved is not None
        assert retrieved.group_id == group.group_id

    def test_get_groups_filtering(self):
        """Test get_groups with filters."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add multiple incidents in same group
        for i in range(3):
            correlator.add_incident(
                incident_id=f"incident_{i:03d}",
                service="api-server",
                region="us-west",
                timestamp=timestamp + timedelta(minutes=i),
                severity="critical",
            )

        # Get groups with minimum incidents
        groups = correlator.get_groups(min_incidents=2)
        assert len(groups) == 1
        assert len(groups[0].incidents) == 3

    def test_correlator_stats(self):
        """Test correlator statistics."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        # Add incidents
        for i in range(3):
            correlator.add_incident(
                incident_id=f"incident_{i:03d}",
                service="api-server",
                region="us-west",
                timestamp=timestamp + timedelta(minutes=i),
                severity="critical",
            )

        stats = correlator.get_stats()

        assert stats["total_incidents"] == 3
        assert stats["total_groups"] == 1
        assert stats["total_correlations"] > 0

    def test_incident_with_anomaly_id(self):
        """Test incident with anomaly reference."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)
        group = correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
            anomaly_id="anomaly_001",
        )

        assert group.incidents[0].anomaly_id == "anomaly_001"

    def test_group_contains_links(self):
        """Test group contains correlation links."""
        correlator = EventCorrelator()

        timestamp = datetime.now(timezone.utc)

        correlator.add_incident(
            incident_id="incident_001",
            service="api-server",
            region="us-west",
            timestamp=timestamp,
            severity="critical",
        )

        group = correlator.add_incident(
            incident_id="incident_002",
            service="api-server",
            region="us-west",
            timestamp=timestamp + timedelta(minutes=2),
            severity="warning",
        )

        assert len(group.links) > 0
        assert group.links[0].correlation_type == CorrelationType.SAME_SERVICE


class TestRootCauseAnalysis:
    """Test root cause analysis."""

    def test_root_cause_creation(self):
        """Test creating root cause analysis."""
        rca = RootCauseAnalysis(
            pattern_type=PatternType.RESOURCE_EXHAUSTION,
            primary_service="api-server",
            primary_metric="cpu_usage",
            confidence=0.85,
            description="High CPU usage on api-server",
            evidence=["cpu_usage spike", "memory pressure"],
        )

        assert rca.pattern_type == PatternType.RESOURCE_EXHAUSTION
        assert rca.confidence == 0.85

    def test_root_cause_to_dict(self):
        """Test root cause serialization."""
        rca = RootCauseAnalysis(
            pattern_type=PatternType.CASCADING_FAILURE,
            primary_service="database",
            primary_metric=None,
            confidence=0.75,
            description="Database failure cascaded to api",
        )

        result = rca.to_dict()
        assert result["pattern_type"] == "cascading_failure"
        assert result["confidence"] == 0.75


class TestPatternSynthesizer:
    """Test pattern synthesis engine."""

    def test_synthesizer_initialization(self):
        """Test synthesizer initialization."""
        synthesizer = PatternSynthesizer()

        assert len(synthesizer.patterns) == 0
        assert synthesizer.synthesis_count == 0

    def test_synthesize_simple_pattern(self):
        """Test synthesizing simple pattern."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
                "metric_name": "cpu_usage",
                "severity": "critical",
            },
            "incident_002": {
                "timestamp": timestamp + timedelta(minutes=2),
                "service": "cache",
                "metric_name": "memory_usage",
                "severity": "warning",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001", "incident_002"],
            affected_services=["api-server", "cache"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp + timedelta(minutes=5),
        )

        assert pattern is not None
        assert len(pattern.incident_ids) == 2
        assert pattern.root_cause.confidence > 0.5

    def test_resource_exhaustion_pattern(self):
        """Test pattern type inference for resource exhaustion."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
                "metric_name": "cpu_usage",
                "severity": "critical",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001"],
            affected_services=["api-server"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp + timedelta(minutes=5),
        )

        assert pattern.root_cause.pattern_type == PatternType.RESOURCE_EXHAUSTION

    def test_cascading_failure_pattern(self):
        """Test pattern type inference for cascading failure."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "database",
                "severity": "critical",
            },
            "incident_002": {
                "timestamp": timestamp + timedelta(minutes=1),
                "service": "api-server",
                "severity": "critical",
            },
            "incident_003": {
                "timestamp": timestamp + timedelta(minutes=2),
                "service": "frontend",
                "severity": "critical",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001", "incident_002", "incident_003"],
            affected_services=["database", "api-server", "frontend"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp + timedelta(minutes=5),
        )

        assert pattern.root_cause.pattern_type == PatternType.CASCADING_FAILURE

    def test_cascade_path_building(self):
        """Test cascade path extraction."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "database",
            },
            "incident_002": {
                "timestamp": timestamp + timedelta(minutes=1),
                "service": "api-server",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001", "incident_002"],
            affected_services=["database", "api-server"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp + timedelta(minutes=5),
        )

        # Cascade should be ordered by timestamp
        assert pattern.cascade_path[0] == "database"
        assert pattern.cascade_path[1] == "api-server"

    def test_severity_determination_critical(self):
        """Test severity determination for critical incidents."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
                "severity": "critical",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001"],
            affected_services=["api-server"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp + timedelta(minutes=5),
        )

        assert pattern.severity == "critical"

    def test_severity_determination_multiple(self):
        """Test severity determination for multiple incidents."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
                "severity": "warning",
            },
            "incident_002": {
                "timestamp": timestamp + timedelta(minutes=1),
                "service": "cache",
                "severity": "warning",
            },
            "incident_003": {
                "timestamp": timestamp + timedelta(minutes=2),
                "service": "database",
                "severity": "warning",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001", "incident_002", "incident_003"],
            affected_services=["api-server", "cache", "database"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp + timedelta(minutes=5),
        )

        # Multiple incidents should raise severity to warning
        assert pattern.severity == "warning"

    def test_get_pattern(self):
        """Test retrieving pattern by ID."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001"],
            affected_services=["api-server"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp,
        )

        retrieved = synthesizer.get_pattern(pattern.pattern_id)
        assert retrieved is not None
        assert retrieved.pattern_id == pattern.pattern_id

    def test_get_patterns_by_type(self):
        """Test filtering patterns by type."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)

        # Synthesize multiple patterns of same type
        for i in range(2):
            incident_details = {
                f"incident_{i:03d}": {
                    "timestamp": timestamp + timedelta(minutes=i),
                    "service": "api-server",
                    "metric_name": "cpu_usage",
                }
            }

            synthesizer.synthesize_pattern(
                incident_ids=[f"incident_{i:03d}"],
                affected_services=["api-server"],
                affected_regions=["us-west"],
                incident_details=incident_details,
                timestamp=timestamp,
            )

        patterns = synthesizer.get_patterns(
            pattern_type=PatternType.RESOURCE_EXHAUSTION
        )
        assert len(patterns) == 2

    def test_synthesizer_stats(self):
        """Test synthesizer statistics."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
            },
        }

        synthesizer.synthesize_pattern(
            incident_ids=["incident_001"],
            affected_services=["api-server"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp,
        )

        stats = synthesizer.get_stats()

        assert stats["total_patterns"] == 1
        assert stats["total_syntheses"] == 1

    def test_merlin_event_format(self):
        """Test conversion to Merlin event format."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001"],
            affected_services=["api-server"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp,
        )

        merlin_event = pattern.to_merlin_event()

        # Verify Merlin contract compliance
        assert "pattern_id" in merlin_event
        assert "incident_ids" in merlin_event
        assert "service" in merlin_event
        assert "region" in merlin_event
        assert "root_cause" in merlin_event
        assert "affected_components" in merlin_event
        assert "cascade_path" in merlin_event
        assert "severity" in merlin_event
        assert "timestamp" in merlin_event

    def test_pattern_to_dict(self):
        """Test pattern serialization."""
        synthesizer = PatternSynthesizer()

        timestamp = datetime.now(timezone.utc)
        incident_details = {
            "incident_001": {
                "timestamp": timestamp,
                "service": "api-server",
            },
        }

        pattern = synthesizer.synthesize_pattern(
            incident_ids=["incident_001"],
            affected_services=["api-server"],
            affected_regions=["us-west"],
            incident_details=incident_details,
            timestamp=timestamp,
        )

        result = pattern.to_dict()
        assert result["pattern_id"] == pattern.pattern_id
        assert "root_cause" in result
        assert isinstance(result["root_cause"], dict)


class TestGlobalSingletons:
    """Test global singleton instances."""

    def test_correlator_singleton(self):
        """Test correlator singleton pattern."""
        correlator1 = get_event_correlator()
        correlator2 = get_event_correlator()

        assert correlator1 is correlator2

    def test_synthesizer_singleton(self):
        """Test synthesizer singleton pattern."""
        synthesizer1 = get_pattern_synthesizer()
        synthesizer2 = get_pattern_synthesizer()

        assert synthesizer1 is synthesizer2
