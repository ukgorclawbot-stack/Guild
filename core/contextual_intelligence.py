"""
Contextual Intelligence System - Environmental and Situational Awareness

This module provides the AAS with environmental and situational awareness by:
1. Monitoring system resources (CPU, memory, running processes, network usage)
2. Discovering available cloud services and student pack benefits
3. Detecting underutilized resources and optimization opportunities
4. Providing smart recommendations for resource utilization
5. Learning from usage patterns to suggest improvements

The system transforms AAS from task-focused to context-aware, enabling it to
make intelligent decisions based on the complete environmental picture.
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import psutil
import platform
import subprocess
import requests
from loguru import logger
import os
import socket


class ResourceType(Enum):
    """Types of resources that can be monitored."""

    COMPUTE = "compute"
    STORAGE = "storage"
    NETWORK = "network"
    CLOUD_SERVICE = "cloud_service"
    DEVELOPMENT_TOOL = "development_tool"
    API_QUOTA = "api_quota"


class OpportunityType(Enum):
    """Types of optimization opportunities."""

    UNDERUTILIZED_RESOURCE = "underutilized_resource"
    AVAILABLE_UPGRADE = "available_upgrade"
    COST_OPTIMIZATION = "cost_optimization"
    PERFORMANCE_IMPROVEMENT = "performance_improvement"
    AUTOMATION_OPPORTUNITY = "automation_opportunity"


@dataclass
class SystemResource:
    """Represents a system resource and its current state."""

    name: str
    resource_type: ResourceType
    current_usage: float  # 0.0-1.0 or actual value
    max_capacity: Optional[float]
    unit: str
    status: str  # "healthy", "warning", "critical", "unknown"
    last_updated: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CloudService:
    """Represents an available cloud service or benefit."""

    name: str
    provider: str  # "github", "microsoft", "google", "amazon", etc.
    service_type: str  # "compute", "storage", "database", "ai", etc.
    available_quota: Optional[str]
    current_usage: Optional[str]
    benefits: List[str]
    access_method: str  # "student_pack", "free_tier", "credits", etc.
    expiry_date: Optional[datetime]
    setup_required: bool
    documentation_url: Optional[str]
    estimated_value: Optional[float]  # USD value if known


@dataclass
class OptimizationOpportunity:
    """Represents an opportunity for optimization or improvement."""

    id: str
    opportunity_type: OpportunityType
    title: str
    description: str
    potential_benefit: str
    effort_required: str  # "low", "medium", "high"
    priority: float  # 0.0-1.0
    estimated_savings: Optional[float]  # USD or percentage
    action_items: List[str]
    resources_involved: List[str]
    confidence: float  # 0.0-1.0
    discovered_at: datetime = field(default_factory=datetime.now)


@dataclass
class EnvironmentalContext:
    """Complete environmental context snapshot."""

    timestamp: datetime
    system_resources: List[SystemResource]
    running_processes: List[Dict[str, Any]]
    cloud_services: List[CloudService]
    network_status: Dict[str, Any]
    development_environment: Dict[str, Any]
    optimization_opportunities: List[OptimizationOpportunity]
    recommendations: List[str]
    health_score: float  # 0.0-1.0


class ContextualIntelligence:
    """
    Contextual Intelligence System that provides environmental and situational awareness.

    This system monitors the complete environment and provides intelligent recommendations
    for resource utilization, optimization opportunities, and system improvements.
    """

    def __init__(self, hub=None, config=None):
        """Initialize the contextual intelligence system."""
        self.hub = hub
        self.config = config

        # Resource monitoring
        self.system_resources: Dict[str, SystemResource] = {}
        self.cloud_services: Dict[str, CloudService] = {}
        self.optimization_opportunities: Dict[str, OptimizationOpportunity] = {}

        # Learning and patterns
        self.usage_patterns: Dict[str, List[float]] = {}
        self.historical_contexts: List[EnvironmentalContext] = []

        # Configuration
        self.monitoring_interval = timedelta(minutes=5)
        self.opportunity_scan_interval = timedelta(hours=1)
        self.last_full_scan = datetime.min
        self.last_opportunity_scan = datetime.min

        # Student pack and service discovery
        self.known_student_benefits = self._initialize_student_benefits()

        logger.info("🌍 Contextual Intelligence System initialized")

    def get_environmental_context(
        self, include_opportunities: bool = True
    ) -> EnvironmentalContext:
        """
        Get complete environmental context with current system state and opportunities.

        Args:
            include_opportunities: Whether to include optimization opportunity analysis

        Returns:
            Complete environmental context snapshot
        """
        logger.info("🔍 Gathering environmental context")

        # Gather system resources
        system_resources = self._scan_system_resources()

        # Get running processes
        running_processes = self._get_running_processes()

        # Scan cloud services
        cloud_services = self._scan_cloud_services()

        # Check network status
        network_status = self._check_network_status()

        # Analyze development environment
        dev_environment = self._analyze_development_environment()

        # Find optimization opportunities
        opportunities = []
        recommendations = []
        if include_opportunities:
            opportunities = self._discover_optimization_opportunities(
                system_resources, cloud_services, running_processes
            )
            recommendations = self._generate_contextual_recommendations(
                system_resources, opportunities
            )

        # Calculate health score
        health_score = self._calculate_environmental_health_score(
            system_resources, opportunities
        )

        context = EnvironmentalContext(
            timestamp=datetime.now(),
            system_resources=system_resources,
            running_processes=running_processes,
            cloud_services=cloud_services,
            network_status=network_status,
            development_environment=dev_environment,
            optimization_opportunities=opportunities,
            recommendations=recommendations,
            health_score=health_score,
        )

        # Store for learning
        self.historical_contexts.append(context)
        if len(self.historical_contexts) > 100:  # Keep last 100 contexts
            self.historical_contexts = self.historical_contexts[-100:]

        logger.success(
            f"🌍 Environmental context gathered: {len(system_resources)} resources, "
            f"{len(opportunities)} opportunities, health={health_score:.2f}"
        )

        return context

    def discover_underutilized_resources(self) -> List[OptimizationOpportunity]:
        """
        Discover resources that are underutilized and could be better leveraged.

        Returns:
            List of underutilization opportunities
        """
        logger.info("🔍 Discovering underutilized resources")

        opportunities = []

        # Check system resources
        for resource in self.system_resources.values():
            if resource.current_usage < 0.3 and resource.resource_type in [
                ResourceType.COMPUTE,
                ResourceType.STORAGE,
            ]:
                opportunity = OptimizationOpportunity(
                    id=f"underutil-{resource.name}",
                    opportunity_type=OpportunityType.UNDERUTILIZED_RESOURCE,
                    title=f"Underutilized {resource.name}",
                    description=f"{resource.name} is only {resource.current_usage*100:.1f}% utilized",
                    potential_benefit="Could handle more workload or be optimized for cost",
                    effort_required="low",
                    priority=0.6,
                    action_items=[
                        f"Consider increasing workload on {resource.name}",
                        "Evaluate if resource can be downsized for cost savings",
                        "Look for automation opportunities",
                    ],
                    resources_involved=[resource.name],
                    confidence=0.8,
                )
                opportunities.append(opportunity)

        # Check cloud services
        for service in self.cloud_services.values():
            if service.current_usage and "unused" in service.current_usage.lower():
                opportunity = OptimizationOpportunity(
                    id=f"unused-{service.name}",
                    opportunity_type=OpportunityType.UNDERUTILIZED_RESOURCE,
                    title=f"Unused {service.provider} {service.name}",
                    description=f"{service.name} from {service.provider} appears unused",
                    potential_benefit=f"Leverage {service.service_type} capabilities: {', '.join(service.benefits[:3])}",
                    effort_required="medium",
                    priority=0.7,
                    estimated_savings=service.estimated_value,
                    action_items=[
                        f"Set up {service.name} integration",
                        "Explore automation opportunities",
                        "Consider migrating workloads",
                    ],
                    resources_involved=[service.name],
                    confidence=0.6,
                )
                opportunities.append(opportunity)

        logger.info(f"💡 Found {len(opportunities)} underutilization opportunities")
        return opportunities

    def get_smart_recommendations(self, context: Optional[str] = None) -> List[str]:
        """
        Get smart recommendations based on current environmental context.

        Args:
            context: Optional context for targeted recommendations

        Returns:
            List of actionable recommendations
        """
        logger.info("🧠 Generating smart recommendations")

        env_context = self.get_environmental_context()
        recommendations = []

        # System performance recommendations
        cpu_resource = next(
            (r for r in env_context.system_resources if "cpu" in r.name.lower()), None
        )
        memory_resource = next(
            (r for r in env_context.system_resources if "memory" in r.name.lower()),
            None,
        )

        if cpu_resource and cpu_resource.current_usage > 0.8:
            recommendations.append(
                "🔥 High CPU usage detected - consider optimizing running processes or upgrading hardware"
            )
        elif cpu_resource and cpu_resource.current_usage < 0.2:
            recommendations.append(
                "💡 Low CPU usage - system can handle more workload or consider power-saving mode"
            )

        if memory_resource and memory_resource.current_usage > 0.9:
            recommendations.append(
                "⚠️ High memory usage - close unnecessary applications or add more RAM"
            )

        # Cloud service recommendations
        unused_services = [
            s
            for s in env_context.cloud_services
            if s.current_usage and "unused" in s.current_usage.lower()
        ]
        if unused_services:
            for service in unused_services[:3]:  # Top 3
                recommendations.append(
                    f"☁️ Consider using {service.provider} {service.name} - {service.benefits[0] if service.benefits else 'available benefit'}"
                )

        # Development environment recommendations
        if env_context.development_environment.get("git_status") == "behind":
            recommendations.append(
                "📦 Git repository is behind - consider pulling latest changes"
            )

        if env_context.development_environment.get("outdated_dependencies"):
            recommendations.append(
                "📚 Some dependencies are outdated - consider updating for security and features"
            )

        # Automation opportunities
        high_priority_opportunities = [
            o
            for o in env_context.optimization_opportunities
            if o.priority > 0.7 and o.effort_required == "low"
        ]

        for opportunity in high_priority_opportunities[:2]:  # Top 2
            recommendations.append(
                f"🚀 {opportunity.title} - {opportunity.potential_benefit}"
            )

        # Context-specific recommendations
        if context:
            if "performance" in context.lower():
                recommendations.extend(
                    self._get_performance_recommendations(env_context)
                )
            elif "cost" in context.lower():
                recommendations.extend(
                    self._get_cost_optimization_recommendations(env_context)
                )
            elif "security" in context.lower():
                recommendations.extend(self._get_security_recommendations(env_context))

        logger.success(f"💡 Generated {len(recommendations)} smart recommendations")
        return recommendations

    def monitor_resource_usage_patterns(self) -> Dict[str, Any]:
        """
        Monitor and analyze resource usage patterns over time.

        Returns:
            Analysis of usage patterns and trends
        """
        logger.info("📊 Analyzing resource usage patterns")

        if len(self.historical_contexts) < 5:
            return {
                "status": "insufficient_data",
                "message": "Need more historical data for pattern analysis",
                "contexts_available": len(self.historical_contexts),
            }

        patterns = {}

        # Analyze CPU usage patterns
        cpu_usage_over_time = []
        memory_usage_over_time = []

        for context in self.historical_contexts[-20:]:  # Last 20 contexts
            cpu_resource = next(
                (r for r in context.system_resources if "cpu" in r.name.lower()), None
            )
            memory_resource = next(
                (r for r in context.system_resources if "memory" in r.name.lower()),
                None,
            )

            if cpu_resource:
                cpu_usage_over_time.append(cpu_resource.current_usage)
            if memory_resource:
                memory_usage_over_time.append(memory_resource.current_usage)

        if cpu_usage_over_time:
            patterns["cpu"] = {
                "average": sum(cpu_usage_over_time) / len(cpu_usage_over_time),
                "peak": max(cpu_usage_over_time),
                "trend": (
                    "increasing"
                    if cpu_usage_over_time[-1] > cpu_usage_over_time[0]
                    else "stable"
                ),
            }

        if memory_usage_over_time:
            patterns["memory"] = {
                "average": sum(memory_usage_over_time) / len(memory_usage_over_time),
                "peak": max(memory_usage_over_time),
                "trend": (
                    "increasing"
                    if memory_usage_over_time[-1] > memory_usage_over_time[0]
                    else "stable"
                ),
            }

        # Analyze opportunity patterns
        opportunity_types = {}
        for context in self.historical_contexts[-10:]:
            for opp in context.optimization_opportunities:
                opp_type = opp.opportunity_type.value
                if opp_type not in opportunity_types:
                    opportunity_types[opp_type] = 0
                opportunity_types[opp_type] += 1

        patterns["opportunities"] = opportunity_types

        # Generate insights
        insights = []
        if patterns.get("cpu", {}).get("average", 0) < 0.3:
            insights.append(
                "System is generally underutilized - consider taking on more workload"
            )
        elif patterns.get("cpu", {}).get("average", 0) > 0.7:
            insights.append(
                "System is consistently busy - consider optimization or hardware upgrade"
            )

        if patterns.get("memory", {}).get("trend") == "increasing":
            insights.append(
                "Memory usage is trending upward - monitor for potential memory leaks"
            )

        return {
            "timestamp": datetime.now().isoformat(),
            "patterns": patterns,
            "insights": insights,
            "data_points": len(self.historical_contexts),
            "analysis_period": "last_20_contexts",
        }

    # Private helper methods

    def _scan_system_resources(self) -> List[SystemResource]:
        """Scan current system resources."""
        resources = []

        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            resources.append(
                SystemResource(
                    name="CPU",
                    resource_type=ResourceType.COMPUTE,
                    current_usage=cpu_percent / 100.0,
                    max_capacity=100.0,
                    unit="percent",
                    status=(
                        "healthy"
                        if cpu_percent < 80
                        else "warning" if cpu_percent < 95 else "critical"
                    ),
                    metadata={
                        "cores": psutil.cpu_count(),
                        "frequency": (
                            psutil.cpu_freq()._asdict() if psutil.cpu_freq() else {}
                        ),
                    },
                )
            )

            # Memory usage
            memory = psutil.virtual_memory()
            resources.append(
                SystemResource(
                    name="Memory",
                    resource_type=ResourceType.COMPUTE,
                    current_usage=memory.percent / 100.0,
                    max_capacity=memory.total,
                    unit="bytes",
                    status=(
                        "healthy"
                        if memory.percent < 80
                        else "warning" if memory.percent < 95 else "critical"
                    ),
                    metadata={"available": memory.available, "used": memory.used},
                )
            )

            # Disk usage
            disk = psutil.disk_usage("/")
            resources.append(
                SystemResource(
                    name="Disk",
                    resource_type=ResourceType.STORAGE,
                    current_usage=disk.percent / 100.0,
                    max_capacity=disk.total,
                    unit="bytes",
                    status=(
                        "healthy"
                        if disk.percent < 80
                        else "warning" if disk.percent < 95 else "critical"
                    ),
                    metadata={"free": disk.free, "used": disk.used},
                )
            )

            # Network interfaces
            network_stats = psutil.net_io_counters()
            if network_stats:
                resources.append(
                    SystemResource(
                        name="Network",
                        resource_type=ResourceType.NETWORK,
                        current_usage=0.5,  # Placeholder - would need more sophisticated monitoring
                        max_capacity=None,
                        unit="bytes/sec",
                        status="healthy",
                        metadata={
                            "bytes_sent": network_stats.bytes_sent,
                            "bytes_recv": network_stats.bytes_recv,
                            "packets_sent": network_stats.packets_sent,
                            "packets_recv": network_stats.packets_recv,
                        },
                    )
                )

        except Exception as e:
            logger.debug(f"Error scanning system resources: {e}")

        return resources

    def _get_running_processes(self) -> List[Dict[str, Any]]:
        """Get information about currently running processes."""
        processes = []

        try:
            for proc in psutil.process_iter(
                ["pid", "name", "cpu_percent", "memory_percent", "status"]
            ):
                try:
                    proc_info = proc.info
                    if (
                        proc_info["cpu_percent"] > 1.0
                        or proc_info["memory_percent"] > 1.0
                    ):  # Only significant processes
                        processes.append(
                            {
                                "pid": proc_info["pid"],
                                "name": proc_info["name"],
                                "cpu_percent": proc_info["cpu_percent"],
                                "memory_percent": proc_info["memory_percent"],
                                "status": proc_info["status"],
                            }
                        )
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except Exception as e:
            logger.debug(f"Error getting running processes: {e}")

        # Sort by resource usage
        processes.sort(
            key=lambda p: p["cpu_percent"] + p["memory_percent"], reverse=True
        )
        return processes[:20]  # Top 20 processes

    def _scan_cloud_services(self) -> List[CloudService]:
        """Scan for available cloud services and student benefits."""
        services = []

        # GitHub Student Developer Pack benefits
        github_services = [
            CloudService(
                name="GitHub Codespaces",
                provider="github",
                service_type="compute",
                available_quota="180 core hours/month",
                current_usage="Unknown - check GitHub dashboard",
                benefits=[
                    "Cloud development environment",
                    "Pre-configured containers",
                    "VS Code in browser",
                ],
                access_method="student_pack",
                expiry_date=None,
                setup_required=False,
                documentation_url="https://docs.github.com/en/codespaces",
                estimated_value=50.0,
            ),
            CloudService(
                name="GitHub Actions",
                provider="github",
                service_type="ci_cd",
                available_quota="3000 minutes/month",
                current_usage="Check repository Actions tab",
                benefits=["CI/CD automation", "Matrix builds", "Artifact storage"],
                access_method="student_pack",
                expiry_date=None,
                setup_required=False,
                documentation_url="https://docs.github.com/en/actions",
                estimated_value=30.0,
            ),
            CloudService(
                name="GitHub Copilot",
                provider="github",
                service_type="ai",
                available_quota="Unlimited",
                current_usage="Active in IDE",
                benefits=["AI code completion", "Chat assistance", "Code explanations"],
                access_method="student_pack",
                expiry_date=None,
                setup_required=False,
                documentation_url="https://docs.github.com/en/copilot",
                estimated_value=100.0,
            ),
        ]
        services.extend(github_services)

        # Microsoft Student Pack benefits
        microsoft_services = [
            CloudService(
                name="Azure Credits",
                provider="microsoft",
                service_type="cloud_platform",
                available_quota="$100/month",
                current_usage="Check Azure portal",
                benefits=["Virtual machines", "Databases", "AI services", "Storage"],
                access_method="student_pack",
                expiry_date=None,
                setup_required=True,
                documentation_url="https://azure.microsoft.com/en-us/free/students/",
                estimated_value=100.0,
            ),
            CloudService(
                name="Visual Studio Enterprise",
                provider="microsoft",
                service_type="development_tool",
                available_quota="Full license",
                current_usage="Not installed",
                benefits=["Advanced debugging", "Code analysis", "Testing tools"],
                access_method="student_pack",
                expiry_date=None,
                setup_required=True,
                documentation_url="https://visualstudio.microsoft.com/vs/",
                estimated_value=250.0,
            ),
        ]
        services.extend(microsoft_services)

        # Google Cloud benefits
        google_services = [
            CloudService(
                name="Google Cloud Credits",
                provider="google",
                service_type="cloud_platform",
                available_quota="$300 initial + $200/year",
                current_usage="Check Google Cloud console",
                benefits=["Compute Engine", "Cloud Storage", "BigQuery", "AI/ML APIs"],
                access_method="student_pack",
                expiry_date=None,
                setup_required=True,
                documentation_url="https://cloud.google.com/edu",
                estimated_value=200.0,
            )
        ]
        services.extend(google_services)

        # Amazon AWS benefits
        amazon_services = [
            CloudService(
                name="AWS Educate Credits",
                provider="amazon",
                service_type="cloud_platform",
                available_quota="$100-200 credits",
                current_usage="Check AWS console",
                benefits=[
                    "EC2 instances",
                    "S3 storage",
                    "Lambda functions",
                    "RDS databases",
                ],
                access_method="student_pack",
                expiry_date=None,
                setup_required=True,
                documentation_url="https://aws.amazon.com/education/awseducate/",
                estimated_value=150.0,
            )
        ]
        services.extend(amazon_services)

        return services

    def _check_network_status(self) -> Dict[str, Any]:
        """Check network connectivity and status."""
        status = {
            "connected": False,
            "latency_ms": None,
            "external_ip": None,
            "dns_working": False,
        }

        try:
            # Check internet connectivity
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            status["connected"] = True

            # Check DNS
            socket.gethostbyname("google.com")
            status["dns_working"] = True

            # Get external IP (optional)
            try:
                response = requests.get("https://httpbin.org/ip", timeout=5)
                if response.status_code == 200:
                    status["external_ip"] = response.json().get("origin")
            except Exception:
                pass

        except Exception as e:
            logger.debug(f"Network check failed: {e}")

        return status

    def _analyze_development_environment(self) -> Dict[str, Any]:
        """Analyze the current development environment."""
        env_info = {
            "platform": platform.system(),
            "python_version": platform.python_version(),
            "git_status": "unknown",
            "outdated_dependencies": False,
            "virtual_env": os.environ.get("VIRTUAL_ENV") is not None,
        }

        try:
            # Check git status
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                if result.stdout.strip():
                    env_info["git_status"] = "dirty"
                else:
                    env_info["git_status"] = "clean"
        except Exception:
            pass

        try:
            # Check if we're behind remote
            result = subprocess.run(
                ["git", "status", "-uno"], capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0 and "behind" in result.stdout:
                env_info["git_status"] = "behind"
        except Exception:
            pass

        return env_info

    def _discover_optimization_opportunities(
        self,
        system_resources: List[SystemResource],
        cloud_services: List[CloudService],
        running_processes: List[Dict[str, Any]],
    ) -> List[OptimizationOpportunity]:
        """Discover optimization opportunities based on current state."""
        opportunities = []

        # Resource optimization opportunities
        cpu_resource = next(
            (r for r in system_resources if "cpu" in r.name.lower()), None
        )
        if cpu_resource and cpu_resource.current_usage < 0.2:
            opportunities.append(
                OptimizationOpportunity(
                    id="cpu-underutil",
                    opportunity_type=OpportunityType.UNDERUTILIZED_RESOURCE,
                    title="CPU Underutilization",
                    description=f"CPU usage is only {cpu_resource.current_usage*100:.1f}%",
                    potential_benefit="Could run more intensive tasks or enable power saving",
                    effort_required="low",
                    priority=0.6,
                    action_items=[
                        "Consider running batch processing tasks",
                        "Enable CPU power management",
                        "Look for parallelizable workloads",
                    ],
                    resources_involved=["CPU"],
                    confidence=0.9,
                )
            )

        # Cloud service opportunities
        unused_cloud_services = [
            s
            for s in cloud_services
            if "unused" in s.current_usage.lower()
            or "unknown" in s.current_usage.lower()
        ]
        for service in unused_cloud_services[:3]:  # Top 3
            opportunities.append(
                OptimizationOpportunity(
                    id=f"cloud-{service.name.lower().replace(' ', '-')}",
                    opportunity_type=OpportunityType.AVAILABLE_UPGRADE,
                    title=f"Leverage {service.name}",
                    description=f"Unused {service.provider} service with {service.estimated_value or 0}$ value",
                    potential_benefit=f"Access to {service.service_type}: {', '.join(service.benefits[:2])}",
                    effort_required="medium" if service.setup_required else "low",
                    priority=0.7,
                    estimated_savings=service.estimated_value,
                    action_items=[
                        (
                            f"Set up {service.name} account"
                            if service.setup_required
                            else f"Start using {service.name}"
                        ),
                        "Integrate with current workflow",
                        "Explore automation possibilities",
                    ],
                    resources_involved=[service.name],
                    confidence=0.8,
                )
            )

        # Process optimization opportunities
        high_cpu_processes = [p for p in running_processes if p["cpu_percent"] > 10]
        if len(high_cpu_processes) > 3:
            opportunities.append(
                OptimizationOpportunity(
                    id="process-optimization",
                    opportunity_type=OpportunityType.PERFORMANCE_IMPROVEMENT,
                    title="Process Optimization",
                    description=f"{len(high_cpu_processes)} processes using significant CPU",
                    potential_benefit="Reduce system load and improve responsiveness",
                    effort_required="medium",
                    priority=0.5,
                    estimated_savings=None,  # No direct cost savings
                    action_items=[
                        "Review high-CPU processes",
                        "Consider process scheduling",
                        "Look for optimization opportunities",
                    ],
                    resources_involved=["CPU", "Memory"],
                    confidence=0.7,
                )
            )

        return opportunities

    def _generate_contextual_recommendations(
        self,
        system_resources: List[SystemResource],
        opportunities: List[OptimizationOpportunity],
    ) -> List[str]:
        """Generate contextual recommendations based on current state."""
        recommendations = []

        # High-priority opportunities
        high_priority_opps = [o for o in opportunities if o.priority > 0.7]
        for opp in high_priority_opps[:3]:
            recommendations.append(f"🎯 {opp.title}: {opp.potential_benefit}")

        # Resource-based recommendations
        for resource in system_resources:
            if resource.status == "critical":
                recommendations.append(
                    f"🚨 Critical: {resource.name} at {resource.current_usage*100:.1f}% - immediate action needed"
                )
            elif resource.status == "warning":
                recommendations.append(
                    f"⚠️ Warning: {resource.name} at {resource.current_usage*100:.1f}% - monitor closely"
                )

        return recommendations

    def _calculate_environmental_health_score(
        self,
        system_resources: List[SystemResource],
        opportunities: List[OptimizationOpportunity],
    ) -> float:
        """Calculate overall environmental health score."""
        score = 1.0

        # Penalize critical resources
        critical_resources = [r for r in system_resources if r.status == "critical"]
        score -= len(critical_resources) * 0.3

        # Penalize warning resources
        warning_resources = [r for r in system_resources if r.status == "warning"]
        score -= len(warning_resources) * 0.1

        # Bonus for optimization opportunities (shows potential)
        high_value_opportunities = [
            o for o in opportunities if o.estimated_savings and o.estimated_savings > 50
        ]
        score += len(high_value_opportunities) * 0.05

        return max(0.0, min(1.0, score))

    def _get_performance_recommendations(
        self, context: EnvironmentalContext
    ) -> List[str]:
        """Get performance-specific recommendations."""
        recommendations = []

        cpu_resource = next(
            (r for r in context.system_resources if "cpu" in r.name.lower()), None
        )
        if cpu_resource and cpu_resource.current_usage > 0.8:
            recommendations.append(
                "🔥 Consider closing unnecessary applications to free up CPU"
            )

        memory_resource = next(
            (r for r in context.system_resources if "memory" in r.name.lower()), None
        )
        if memory_resource and memory_resource.current_usage > 0.9:
            recommendations.append(
                "💾 Memory is nearly full - restart applications or add more RAM"
            )

        return recommendations

    def _get_cost_optimization_recommendations(
        self, context: EnvironmentalContext
    ) -> List[str]:
        """Get cost optimization recommendations."""
        recommendations = []

        # Look for unused cloud services
        unused_services = [
            s for s in context.cloud_services if "unused" in s.current_usage.lower()
        ]
        total_unused_value = sum(s.estimated_value or 0 for s in unused_services)

        if total_unused_value > 100:
            recommendations.append(
                f"💰 ${total_unused_value:.0f} in unused cloud services - consider activation"
            )

        return recommendations

    def _get_security_recommendations(self, context: EnvironmentalContext) -> List[str]:
        """Get security-specific recommendations."""
        recommendations = []

        if not context.network_status.get("dns_working"):
            recommendations.append(
                "🔒 DNS issues detected - check network security settings"
            )

        if context.development_environment.get("git_status") == "dirty":
            recommendations.append(
                "📝 Uncommitted changes detected - secure your work with git commit"
            )

        return recommendations

    def _initialize_student_benefits(self) -> Dict[str, List[str]]:
        """Initialize known student pack benefits."""
        return {
            "github": [
                "GitHub Copilot",
                "GitHub Codespaces",
                "GitHub Actions",
                "GitHub Advanced Security",
                "GitHub Packages",
            ],
            "microsoft": [
                "Azure Credits",
                "Visual Studio Enterprise",
                "Office 365",
                "Windows Server",
                "SQL Server Developer",
            ],
            "google": [
                "Google Cloud Credits",
                "Google Workspace",
                "Firebase",
                "Google Maps API",
                "YouTube API",
            ],
            "amazon": [
                "AWS Educate Credits",
                "EC2 instances",
                "S3 Storage",
                "Lambda Functions",
                "RDS Databases",
            ],
        }
