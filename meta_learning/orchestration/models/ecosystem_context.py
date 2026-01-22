"""
Ecosystem Context Data Models

This module defines data models for representing the current state of the plugin ecosystem.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Set
from enum import Enum
import time


class PluginStatus(Enum):
    """Status of plugins in the ecosystem"""

    ACTIVE = "active"
    INACTIVE = "inactive"
    DEVELOPING = "developing"
    DEPRECATED = "deprecated"
    ERROR = "error"


class CapabilityType(Enum):
    """Types of capabilities in the ecosystem"""

    WEB_SCRAPING = "web_scraping"
    DATA_PROCESSING = "data_processing"
    API_INTEGRATION = "api_integration"
    AUTOMATION = "automation"
    MACHINE_LEARNING = "machine_learning"
    USER_INTERFACE = "user_interface"
    DATABASE = "database"
    COMMUNICATION = "communication"
    SECURITY = "security"
    MONITORING = "monitoring"
    UNKNOWN = "unknown"


@dataclass
class PluginInfo:
    """Information about a plugin in the ecosystem"""

    plugin_name: str
    plugin_id: str
    status: PluginStatus
    version: str
    capabilities: List[CapabilityType]
    performance_metrics: Dict[str, float]
    resource_usage: Dict[str, float]
    last_updated: float
    dependencies: List[str] = field(default_factory=list)
    mystical_energy: float = 100.0
    guild_integration: bool = False

    @property
    def is_healthy(self) -> bool:
        """Check if plugin is in healthy state"""
        return (
            self.status == PluginStatus.ACTIVE
            and self.performance_metrics.get("success_rate", 0) > 0.8
        )

    @property
    def resource_efficiency(self) -> float:
        """Calculate resource efficiency score"""
        cpu_usage = self.resource_usage.get("cpu_percent", 0)
        memory_usage = self.resource_usage.get("memory_mb", 0)
        # Lower usage = higher efficiency
        return max(0, 1.0 - (cpu_usage / 100 + memory_usage / 1000) / 2)


@dataclass
class CapabilityInfo:
    """Information about a capability in the ecosystem"""

    capability_type: CapabilityType
    capability_name: str
    providing_plugins: List[str]
    performance_score: float
    usage_frequency: float
    last_used: float
    dependencies: List[str] = field(default_factory=list)

    @property
    def is_critical(self) -> bool:
        """Check if capability is critical to ecosystem"""
        return (
            self.usage_frequency > 0.7
            and self.performance_score > 0.8
            and len(self.providing_plugins) >= 1
        )

    @property
    def redundancy_level(self) -> str:
        """Get redundancy level for capability"""
        plugin_count = len(self.providing_plugins)
        if plugin_count == 0:
            return "missing"
        elif plugin_count == 1:
            return "single_point_of_failure"
        elif plugin_count <= 3:
            return "low_redundancy"
        else:
            return "high_redundancy"


@dataclass
class PerformanceTargets:
    """Performance targets for the ecosystem"""

    target_success_rate: float = 0.95
    target_response_time_ms: float = 1000.0
    target_throughput_per_hour: int = 10000
    target_resource_efficiency: float = 0.8
    target_availability: float = 0.99
    max_error_rate: float = 0.05

    def evaluate_performance(self, actual_metrics: Dict[str, float]) -> Dict[str, bool]:
        """Evaluate if actual performance meets targets"""
        return {
            "success_rate": actual_metrics.get("success_rate", 0)
            >= self.target_success_rate,
            "response_time": actual_metrics.get("response_time_ms", float("inf"))
            <= self.target_response_time_ms,
            "throughput": actual_metrics.get("throughput_per_hour", 0)
            >= self.target_throughput_per_hour,
            "resource_efficiency": actual_metrics.get("resource_efficiency", 0)
            >= self.target_resource_efficiency,
            "availability": actual_metrics.get("availability", 0)
            >= self.target_availability,
            "error_rate": actual_metrics.get("error_rate", 1.0) <= self.max_error_rate,
        }


@dataclass
class CompatibilityRequirements:
    """Compatibility requirements for new plugins"""

    required_python_version: str = "3.8+"
    required_dependencies: List[str] = field(default_factory=list)
    forbidden_dependencies: List[str] = field(default_factory=list)
    required_interfaces: List[str] = field(default_factory=list)
    resource_limits: Dict[str, float] = field(
        default_factory=lambda: {
            "max_memory_mb": 512,
            "max_cpu_percent": 25.0,
            "max_disk_mb": 100,
        }
    )
    security_requirements: List[str] = field(
        default_factory=lambda: [
            "no_arbitrary_code_execution",
            "input_validation_required",
            "secure_communication_only",
        ]
    )

    def check_compatibility(
        self, plugin_requirements: Dict[str, Any]
    ) -> Dict[str, bool]:
        """Check if plugin requirements are compatible"""
        results = {}

        # Check Python version (simplified)
        results["python_version"] = True  # Would implement version checking

        # Check dependencies
        plugin_deps = plugin_requirements.get("dependencies", [])
        results["forbidden_dependencies"] = not any(
            dep in plugin_deps for dep in self.forbidden_dependencies
        )

        # Check resource limits
        plugin_resources = plugin_requirements.get("resource_usage", {})
        results["resource_limits"] = all(
            plugin_resources.get(resource, 0) <= limit
            for resource, limit in self.resource_limits.items()
        )

        return results


@dataclass
class EcosystemFeedback:
    """Feedback from the ecosystem about performance and issues"""

    user_satisfaction_score: float
    performance_issues: List[str]
    capability_gaps: List[str]
    improvement_suggestions: List[str]
    error_patterns: Dict[str, int]
    success_patterns: Dict[str, int]
    feedback_timestamp: float = field(default_factory=time.time)

    @property
    def overall_health_score(self) -> float:
        """Calculate overall ecosystem health score"""
        issue_penalty = len(self.performance_issues) * 0.1
        gap_penalty = len(self.capability_gaps) * 0.05
        return max(0, self.user_satisfaction_score - issue_penalty - gap_penalty)


@dataclass
class EcosystemContext:
    """Complete context of the plugin ecosystem"""

    existing_plugins: Dict[str, PluginInfo]
    capabilities: Dict[str, CapabilityInfo]
    performance_targets: PerformanceTargets
    compatibility_requirements: CompatibilityRequirements
    feedback: EcosystemFeedback
    context_timestamp: float = field(default_factory=time.time)

    # Computed properties
    total_plugins: int = field(init=False)
    active_plugins: int = field(init=False)
    total_capabilities: int = field(init=False)
    ecosystem_health_score: float = field(init=False)

    def __post_init__(self):
        """Compute derived fields after initialization"""
        self.total_plugins = len(self.existing_plugins)
        self.active_plugins = sum(
            1 for p in self.existing_plugins.values() if p.status == PluginStatus.ACTIVE
        )
        self.total_capabilities = len(self.capabilities)
        self.ecosystem_health_score = self._calculate_ecosystem_health()

    def _calculate_ecosystem_health(self) -> float:
        """Calculate overall ecosystem health score"""
        if not self.existing_plugins:
            return 0.0

        # Plugin health component
        healthy_plugins = sum(1 for p in self.existing_plugins.values() if p.is_healthy)
        plugin_health = healthy_plugins / len(self.existing_plugins)

        # Capability coverage component
        critical_capabilities = sum(
            1 for c in self.capabilities.values() if c.is_critical
        )
        capability_coverage = (
            critical_capabilities / len(self.capabilities) if self.capabilities else 0
        )

        # Feedback component
        feedback_score = self.feedback.overall_health_score

        # Weighted average
        return plugin_health * 0.4 + capability_coverage * 0.3 + feedback_score * 0.3

    def get_capability_gaps(self) -> List[str]:
        """Identify capability gaps in the ecosystem"""
        gaps = []

        # Check for missing critical capability types
        existing_types = {cap.capability_type for cap in self.capabilities.values()}
        critical_types = {
            CapabilityType.WEB_SCRAPING,
            CapabilityType.API_INTEGRATION,
            CapabilityType.AUTOMATION,
            CapabilityType.DATA_PROCESSING,
        }

        missing_types = critical_types - existing_types
        gaps.extend(
            [f"Missing {cap_type.value} capability" for cap_type in missing_types]
        )

        # Check for single points of failure
        for cap_name, cap_info in self.capabilities.items():
            if (
                cap_info.redundancy_level == "single_point_of_failure"
                and cap_info.is_critical
            ):
                gaps.append(f"Single point of failure: {cap_name}")

        # Add feedback-identified gaps
        gaps.extend(self.feedback.capability_gaps)

        return gaps

    def get_optimization_opportunities(self) -> List[str]:
        """Identify optimization opportunities in the ecosystem"""
        opportunities = []

        # Check for resource-inefficient plugins
        for plugin_name, plugin_info in self.existing_plugins.items():
            if plugin_info.resource_efficiency < 0.5:
                opportunities.append(f"Optimize resource usage for {plugin_name}")

        # Check for underperforming capabilities
        for cap_name, cap_info in self.capabilities.items():
            if cap_info.performance_score < 0.7:
                opportunities.append(f"Improve performance of {cap_name}")

        # Add feedback-identified improvements
        opportunities.extend(self.feedback.improvement_suggestions)

        return opportunities

    def get_plugin_recommendations(
        self, candidate_capabilities: List[str]
    ) -> Dict[str, float]:
        """Get recommendations for plugin integration based on capabilities"""
        recommendations = {}

        # Score based on capability gaps
        gaps = self.get_capability_gaps()
        gap_score = sum(
            1
            for cap in candidate_capabilities
            if any(cap.lower() in gap.lower() for gap in gaps)
        )
        recommendations["gap_filling_score"] = gap_score / len(gaps) if gaps else 0

        # Score based on redundancy improvement
        redundancy_score = 0
        for cap in candidate_capabilities:
            matching_caps = [
                c
                for c in self.capabilities.values()
                if cap.lower() in c.capability_name.lower()
            ]
            if (
                matching_caps
                and matching_caps[0].redundancy_level == "single_point_of_failure"
            ):
                redundancy_score += 1
        recommendations["redundancy_improvement_score"] = (
            redundancy_score / len(candidate_capabilities)
            if candidate_capabilities
            else 0
        )

        # Score based on performance enhancement potential
        performance_score = 0
        for cap in candidate_capabilities:
            matching_caps = [
                c
                for c in self.capabilities.values()
                if cap.lower() in c.capability_name.lower()
            ]
            if matching_caps and matching_caps[0].performance_score < 0.8:
                performance_score += 1
        recommendations["performance_enhancement_score"] = (
            performance_score / len(candidate_capabilities)
            if candidate_capabilities
            else 0
        )

        return recommendations

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "ecosystem_summary": {
                "total_plugins": self.total_plugins,
                "active_plugins": self.active_plugins,
                "total_capabilities": self.total_capabilities,
                "ecosystem_health_score": self.ecosystem_health_score,
                "context_timestamp": self.context_timestamp,
            },
            "plugins": {
                name: {
                    "status": info.status.value,
                    "capabilities": [c.value for c in info.capabilities],
                    "performance_score": info.performance_metrics.get(
                        "success_rate", 0
                    ),
                    "resource_efficiency": info.resource_efficiency,
                    "is_healthy": info.is_healthy,
                }
                for name, info in self.existing_plugins.items()
            },
            "capabilities": {
                name: {
                    "type": info.capability_type.value,
                    "providing_plugins": info.providing_plugins,
                    "performance_score": info.performance_score,
                    "redundancy_level": info.redundancy_level,
                    "is_critical": info.is_critical,
                }
                for name, info in self.capabilities.items()
            },
            "analysis": {
                "capability_gaps": self.get_capability_gaps(),
                "optimization_opportunities": self.get_optimization_opportunities(),
                "overall_health": self.ecosystem_health_score,
                "feedback_score": self.feedback.overall_health_score,
            },
        }
