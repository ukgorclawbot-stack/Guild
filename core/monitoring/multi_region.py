#!/usr/bin/env python3
"""
Multi-Region Monitoring - Coordinates incident detection and correlation across 3 regions.

Enables:
- Regional separation (US-West, EU-West, APAC-Southeast)
- Prometheus federation for global visibility
- Regional incident correlation
- Cross-region cascade detection
- Regional SLA tracking and reporting

Phase 2B Tier 1: Multi-region incident detection coordination
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Set
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class Region(str, Enum):
    """Supported regions for multi-region monitoring."""

    US_WEST = "us-west"
    EU_WEST = "eu-west"
    APAC_SOUTHEAST = "apac-southeast"


@dataclass
class RegionConfig:
    """Configuration for a monitoring region."""

    region_id: str
    region_name: str
    prometheus_url: str
    alertmanager_url: str
    grafana_url: str
    services: List[str] = field(default_factory=list)
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class RegionalMetric:
    """Metric snapshot from a region."""

    region_id: str
    metric_name: str
    value: float
    labels: Dict[str, str]
    timestamp: float
    ttl_seconds: int = 300  # 5 minute default

    def is_current(self, now: Optional[float] = None) -> bool:
        """Check if metric is current (not stale)."""
        if now is None:
            now = datetime.now(timezone.utc).timestamp()

        age = now - self.timestamp
        return age <= self.ttl_seconds

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "region_id": self.region_id,
            "metric_name": self.metric_name,
            "value": self.value,
            "labels": self.labels,
            "timestamp": datetime.fromtimestamp(
                self.timestamp, tz=timezone.utc
            ).isoformat(),
            "is_current": self.is_current(),
        }


@dataclass
class RegionalIncident:
    """Incident detected in a region."""

    incident_id: str
    region_id: str
    service: str
    severity: str
    root_cause: str
    detected_at: float
    affected_metrics: List[str] = field(default_factory=list)
    cascaded_to_regions: Set[str] = field(default_factory=set)
    resolved: bool = False
    resolved_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "incident_id": self.incident_id,
            "region_id": self.region_id,
            "service": self.service,
            "severity": self.severity,
            "root_cause": self.root_cause,
            "detected_at": datetime.fromtimestamp(
                self.detected_at, tz=timezone.utc
            ).isoformat(),
            "affected_metrics": self.affected_metrics,
            "cascaded_to_regions": list(self.cascaded_to_regions),
            "resolved": self.resolved,
            "resolved_at": datetime.fromtimestamp(
                self.resolved_at, tz=timezone.utc
            ).isoformat()
            if self.resolved_at
            else None,
        }


class MultiRegionMonitor:
    """Coordinates monitoring across multiple regions."""

    # Default regional configurations
    DEFAULT_REGIONS = {
        Region.US_WEST.value: RegionConfig(
            region_id=Region.US_WEST.value,
            region_name="US-West (us-west-2)",
            prometheus_url="http://prometheus-us-west:9090",
            alertmanager_url="http://alertmanager-us-west:9093",
            grafana_url="http://grafana-us-west:3000",
            services=["api", "auth", "payment", "notification"],
        ),
        Region.EU_WEST.value: RegionConfig(
            region_id=Region.EU_WEST.value,
            region_name="EU-West (eu-west-1)",
            prometheus_url="http://prometheus-eu-west:9090",
            alertmanager_url="http://alertmanager-eu-west:9093",
            grafana_url="http://grafana-eu-west:3000",
            services=["api", "auth", "gdpr-processor", "analytics"],
        ),
        Region.APAC_SOUTHEAST.value: RegionConfig(
            region_id=Region.APAC_SOUTHEAST.value,
            region_name="APAC-Southeast (ap-southeast-1)",
            prometheus_url="http://prometheus-apac-southeast:9090",
            alertmanager_url="http://alertmanager-apac-southeast:9093",
            grafana_url="http://grafana-apac-southeast:3000",
            services=["api", "cache", "database-replica", "reporting"],
        ),
    }

    def __init__(self, regions: Optional[Dict[str, RegionConfig]] = None):
        """Initialize multi-region monitor.

        Args:
            regions: Optional custom region configurations (defaults to standard 3 regions)
        """
        self.regions = regions or self.DEFAULT_REGIONS.copy()
        self.regional_metrics: Dict[str, List[RegionalMetric]] = {
            region_id: [] for region_id in self.regions
        }
        self.incidents: Dict[str, RegionalIncident] = {}
        self.cascade_cache: Dict[str, Set[str]] = {}

    def add_region(self, region_config: RegionConfig) -> bool:
        """Add a new region configuration.

        Args:
            region_config: Region configuration

        Returns:
            True if added, False if region already exists
        """
        if region_config.region_id in self.regions:
            logger.warning(f"Region {region_config.region_id} already exists")
            return False

        self.regions[region_config.region_id] = region_config
        self.regional_metrics[region_config.region_id] = []
        logger.info(f"Added region: {region_config.region_name}")
        return True

    def record_metric(
        self,
        region_id: str,
        metric_name: str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
    ) -> bool:
        """Record a metric from a region.

        Args:
            region_id: Region identifier
            metric_name: Name of metric
            value: Metric value
            labels: Optional labels

        Returns:
            True if recorded, False if region not found
        """
        if region_id not in self.regions:
            logger.warning(f"Region {region_id} not found")
            return False

        metric = RegionalMetric(
            region_id=region_id,
            metric_name=metric_name,
            value=value,
            labels=labels or {},
            timestamp=datetime.now(timezone.utc).timestamp(),
        )

        self.regional_metrics[region_id].append(metric)

        # Keep only last 1000 metrics per region
        if len(self.regional_metrics[region_id]) > 1000:
            self.regional_metrics[region_id] = self.regional_metrics[region_id][-1000:]

        return True

    def report_incident(
        self,
        incident_id: str,
        region_id: str,
        service: str,
        severity: str,
        root_cause: str,
        affected_metrics: Optional[List[str]] = None,
    ) -> bool:
        """Report an incident in a region.

        Args:
            incident_id: Unique incident identifier
            region_id: Region where incident occurred
            service: Service affected
            severity: Severity level (critical, high, medium, low)
            root_cause: Root cause analysis
            affected_metrics: Metrics affected by incident

        Returns:
            True if reported, False if incident already exists
        """
        if incident_id in self.incidents:
            logger.warning(f"Incident {incident_id} already reported")
            return False

        if region_id not in self.regions:
            logger.warning(f"Region {region_id} not found")
            return False

        incident = RegionalIncident(
            incident_id=incident_id,
            region_id=region_id,
            service=service,
            severity=severity,
            root_cause=root_cause,
            detected_at=datetime.now(timezone.utc).timestamp(),
            affected_metrics=affected_metrics or [],
        )

        self.incidents[incident_id] = incident

        # Detect cascades to other regions
        cascaded = self._detect_cascades(incident)
        if cascaded:
            incident.cascaded_to_regions = set(cascaded)
            self.cascade_cache[incident_id] = set(cascaded)
            logger.info(f"Incident {incident_id} cascaded to regions: {cascaded}")

        logger.info(
            f"Reported incident {incident_id} in {region_id}: {service} ({severity})"
        )
        return True

    def _detect_cascades(self, incident: RegionalIncident) -> List[str]:
        """Detect if incident cascades to other regions.

        Cascade detection logic:
        - If service is in multiple regions and metrics are degraded
        - If cross-region dependency is affected

        Args:
            incident: Incident to check for cascades

        Returns:
            List of region IDs affected by cascade
        """
        cascaded = []

        # Check if service exists in other regions
        for region_id, config in self.regions.items():
            if region_id == incident.region_id:
                continue

            if incident.service in config.services:
                # Check if metrics are degraded in other region
                if self._is_region_degraded(region_id, incident.affected_metrics):
                    cascaded.append(region_id)

        return cascaded

    def _is_region_degraded(self, region_id: str, affected_metrics: List[str]) -> bool:
        """Check if region shows signs of degradation.

        Args:
            region_id: Region to check
            affected_metrics: Metrics to check

        Returns:
            True if degradation detected
        """
        if not affected_metrics:
            return False

        metrics = self.regional_metrics.get(region_id, [])

        # Check if any affected metrics are stale or missing
        metric_names = {m.metric_name for m in metrics if m.is_current()}

        for metric in affected_metrics:
            if metric not in metric_names:
                return True  # Metric missing or stale = degradation

        return False

    def resolve_incident(self, incident_id: str) -> bool:
        """Mark incident as resolved.

        Args:
            incident_id: Incident to resolve

        Returns:
            True if resolved, False if not found
        """
        incident = self.incidents.get(incident_id)
        if not incident:
            return False

        incident.resolved = True
        incident.resolved_at = datetime.now(timezone.utc).timestamp()
        logger.info(f"Resolved incident {incident_id}")
        return True

    def get_region_status(self, region_id: str) -> Dict[str, Any]:
        """Get status of a region.

        Args:
            region_id: Region identifier

        Returns:
            Dictionary with region status
        """
        if region_id not in self.regions:
            return {}

        config = self.regions[region_id]

        # Count incidents
        region_incidents = [
            i
            for i in self.incidents.values()
            if i.region_id == region_id and not i.resolved
        ]

        # Get recent metrics
        metrics = [
            m for m in self.regional_metrics.get(region_id, []) if m.is_current()
        ]

        return {
            "region_id": region_id,
            "region_name": config.region_name,
            "enabled": config.enabled,
            "services": config.services,
            "active_incidents": len(region_incidents),
            "incident_severity_distribution": self._get_severity_distribution(
                region_incidents
            ),
            "recent_metrics_count": len(metrics),
            "prometheus_url": config.prometheus_url,
            "grafana_url": config.grafana_url,
        }

    def _get_severity_distribution(
        self, incidents: List[RegionalIncident]
    ) -> Dict[str, int]:
        """Get distribution of incident severities.

        Args:
            incidents: List of incidents

        Returns:
            Dictionary with severity counts
        """
        distribution = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for incident in incidents:
            severity = incident.severity.lower()
            if severity in distribution:
                distribution[severity] += 1
        return distribution

    def get_global_status(self) -> Dict[str, Any]:
        """Get global multi-region status.

        Returns:
            Dictionary with global status
        """
        active_incidents = [i for i in self.incidents.values() if not i.resolved]
        resolved_incidents = [i for i in self.incidents.values() if i.resolved]

        regional_statuses = {}
        for region_id in self.regions:
            if self.regions[region_id].enabled:
                regional_statuses[region_id] = self.get_region_status(region_id)

        return {
            "regions_monitored": len([r for r in self.regions.values() if r.enabled]),
            "active_incidents_global": len(active_incidents),
            "resolved_incidents": len(resolved_incidents),
            "incidents_by_severity": self._get_severity_distribution(active_incidents),
            "cascaded_incidents": len(
                [i for i in active_incidents if i.cascaded_to_regions]
            ),
            "regional_statuses": regional_statuses,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def list_incidents(
        self, region_id: Optional[str] = None, active_only: bool = True
    ) -> List[Dict[str, Any]]:
        """List incidents.

        Args:
            region_id: Optional filter by region
            active_only: Filter to active incidents

        Returns:
            List of incident dictionaries
        """
        result = []
        for incident in self.incidents.values():
            if active_only and incident.resolved:
                continue

            if region_id and incident.region_id != region_id:
                continue

            result.append(incident.to_dict())

        return result

    def get_stats(self) -> Dict[str, Any]:
        """Get monitor statistics.

        Returns:
            Dictionary with stats
        """
        return {
            "regions_configured": len(self.regions),
            "regions_enabled": len([r for r in self.regions.values() if r.enabled]),
            "total_incidents": len(self.incidents),
            "active_incidents": len(
                [i for i in self.incidents.values() if not i.resolved]
            ),
            "resolved_incidents": len(
                [i for i in self.incidents.values() if i.resolved]
            ),
            "cascaded_incidents": len(
                [
                    i
                    for i in self.incidents.values()
                    if i.cascaded_to_regions and not i.resolved
                ]
            ),
            "total_metrics_recorded": sum(
                len(m) for m in self.regional_metrics.values()
            ),
            "regions": {
                region_id: {
                    "name": config.region_name,
                    "services": len(config.services),
                    "metrics": len(
                        [
                            m
                            for m in self.regional_metrics.get(region_id, [])
                            if m.is_current()
                        ]
                    ),
                }
                for region_id, config in self.regions.items()
            },
        }


# Global singleton instance
_multi_region_monitor: Optional[MultiRegionMonitor] = None


def get_multi_region_monitor() -> MultiRegionMonitor:
    """Get or create the global multi-region monitor.

    Returns:
        MultiRegionMonitor instance
    """
    global _multi_region_monitor

    if _multi_region_monitor is None:
        _multi_region_monitor = MultiRegionMonitor()

    return _multi_region_monitor
