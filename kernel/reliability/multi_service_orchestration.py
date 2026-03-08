"""
Multi-Service Orchestration - Phase 3.7.1

Orchestrates predictions and remediations across multiple services.
Enables autonomous decision-making at the fleet level.
"""

import asyncio
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
import json


class ServiceStatus(Enum):
    """Service operational status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class ServiceType(Enum):
    """Types of services in the fleet."""
    API = "api"
    WORKER = "worker"
    CACHE = "cache"
    DATABASE = "database"
    QUEUE = "queue"
    MESSAGING = "messaging"
    STORAGE = "storage"


@dataclass
class ServiceMetrics:
    """Metrics for a single service."""
    service_id: str
    service_type: ServiceType
    status: ServiceStatus
    cpu_percent: float
    memory_percent: float
    latency_ms: float
    error_rate: float
    throughput: float
    timestamp: datetime
    
    # Dependency tracking
    dependencies: Set[str] = field(default_factory=set)
    dependents: Set[str] = field(default_factory=set)


@dataclass
class ServiceDependency:
    """Represents a dependency between two services."""
    source_service: str
    target_service: str
    dependency_type: str  # "direct", "indirect", "transitive"
    criticality: str  # "critical", "high", "medium", "low"
    last_check: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "active"


@dataclass
class FleetDecision:
    """A decision made at the fleet level."""
    decision_id: str
    service_id: str
    action: str
    reason: str
    confidence: float
    scope: str  # "service", "dependency", "fleet"
    timestamp: datetime
    executed: bool = False
    result: Optional[str] = None


class ServiceRegistry:
    """Maintains registry of all services in the fleet."""

    def __init__(self):
        """Initialize service registry."""
        self.services: Dict[str, ServiceMetrics] = {}
        self.dependencies: List[ServiceDependency] = []
        self.last_sync: Optional[datetime] = None

    def register_service(self, metrics: ServiceMetrics) -> None:
        """Register or update a service."""
        self.services[metrics.service_id] = metrics
        self.last_sync = datetime.now(timezone.utc)

    def get_service(self, service_id: str) -> Optional[ServiceMetrics]:
        """Get service metrics by ID."""
        return self.services.get(service_id)

    def get_services_by_type(self, service_type: ServiceType) -> List[ServiceMetrics]:
        """Get all services of a specific type."""
        return [
            s for s in self.services.values()
            if s.service_type == service_type
        ]

    def get_healthy_services(self) -> List[ServiceMetrics]:
        """Get all healthy services."""
        return [
            s for s in self.services.values()
            if s.status == ServiceStatus.HEALTHY
        ]

    def get_unhealthy_services(self) -> List[ServiceMetrics]:
        """Get all unhealthy services."""
        return [
            s for s in self.services.values()
            if s.status == ServiceStatus.UNHEALTHY
        ]

    def add_dependency(self, dependency: ServiceDependency) -> None:
        """Record a service dependency."""
        self.dependencies.append(dependency)
        
        # Update service objects
        if source := self.get_service(dependency.source_service):
            source.dependents.add(dependency.target_service)
        if target := self.get_service(dependency.target_service):
            target.dependencies.add(dependency.source_service)

    def get_dependencies_for(self, service_id: str) -> List[ServiceDependency]:
        """Get dependencies for a service."""
        return [
            d for d in self.dependencies
            if d.source_service == service_id or d.target_service == service_id
        ]

    def get_critical_path(self, service_id: str) -> List[str]:
        """Get critical path of dependencies."""
        path = [service_id]
        visited = {service_id}

        if service := self.get_service(service_id):
            for dep_id in service.dependencies:
                if dep_id not in visited:
                    path.extend(self._trace_dependencies(dep_id, visited))

        return path

    def _trace_dependencies(self, service_id: str, visited: Set[str]) -> List[str]:
        """Trace dependencies recursively."""
        if service_id in visited:
            return []

        visited.add(service_id)
        path = [service_id]

        if service := self.get_service(service_id):
            for dep_id in service.dependencies:
                if dep_id not in visited:
                    path.extend(self._trace_dependencies(dep_id, visited))

        return path

    def get_fleet_health_score(self) -> float:
        """Calculate overall fleet health (0-1)."""
        if not self.services:
            return 0.0

        healthy = sum(
            1 for s in self.services.values()
            if s.status == ServiceStatus.HEALTHY
        )
        return healthy / len(self.services)


class DependencyAnalyzer:
    """Analyzes service dependencies and impact."""

    def __init__(self, registry: ServiceRegistry):
        """Initialize analyzer."""
        self.registry = registry

    def analyze_failure_impact(self, service_id: str) -> Dict[str, Any]:
        """Analyze impact if a service fails."""
        impacted_services = set()
        impact_level = "none"

        # Find all dependent services
        if service := self.registry.get_service(service_id):
            for dep_id in service.dependents:
                impacted_services.add(dep_id)

                # Find transitive dependencies
                if dep := self.registry.get_service(dep_id):
                    impacted_services.update(dep.dependents)

        # Calculate impact level
        if not impacted_services:
            impact_level = "isolated"
        elif len(impacted_services) <= 3:
            impact_level = "low"
        elif len(impacted_services) <= 10:
            impact_level = "medium"
        else:
            impact_level = "high"

        return {
            "service_id": service_id,
            "impacted_count": len(impacted_services),
            "impacted_services": list(impacted_services),
            "impact_level": impact_level,
        }

    def find_bottlenecks(self) -> List[str]:
        """Identify bottleneck services."""
        bottlenecks = []

        for service_id, service in self.registry.services.items():
            # Service with many dependents is a bottleneck
            if len(service.dependents) >= 5:
                bottlenecks.append(service_id)
            # Service with high latency
            elif service.latency_ms > 100:
                bottlenecks.append(service_id)
            # Service with high error rate
            elif service.error_rate > 0.01:
                bottlenecks.append(service_id)

        return bottlenecks

    def find_vulnerable_paths(self) -> List[List[str]]:
        """Find dependency chains that are vulnerable."""
        vulnerable_paths = []

        for service_id in self.registry.services:
            critical_path = self.registry.get_critical_path(service_id)

            # Path is vulnerable if it has:
            # 1. More than 5 hops
            # 2. An unhealthy service
            # 3. A bottleneck service
            if len(critical_path) > 5:
                vulnerable_paths.append(critical_path)
            else:
                for path_service in critical_path:
                    if svc := self.registry.get_service(path_service):
                        if svc.status != ServiceStatus.HEALTHY:
                            vulnerable_paths.append(critical_path)
                            break

        return vulnerable_paths


class MultiServiceOrchestrator:
    """Orchestrates autonomous decisions across the fleet."""

    def __init__(self):
        """Initialize orchestrator."""
        self.registry = ServiceRegistry()
        self.analyzer = DependencyAnalyzer(self.registry)
        self.decisions: List[FleetDecision] = []
        self.start_time = datetime.now(timezone.utc)

    async def sync_fleet_metrics(
        self, services_data: List[Dict[str, Any]]
    ) -> None:
        """Sync metrics from all services."""
        for svc_data in services_data:
            metrics = ServiceMetrics(
                service_id=svc_data["id"],
                service_type=ServiceType[svc_data.get("type", "API").upper()],
                status=ServiceStatus[svc_data.get("status", "UNKNOWN").upper()],
                cpu_percent=svc_data.get("cpu", 0.0),
                memory_percent=svc_data.get("memory", 0.0),
                latency_ms=svc_data.get("latency", 0.0),
                error_rate=svc_data.get("error_rate", 0.0),
                throughput=svc_data.get("throughput", 0.0),
                timestamp=datetime.now(timezone.utc),
            )
            self.registry.register_service(metrics)

    def add_dependency(
        self,
        source: str,
        target: str,
        dep_type: str = "direct",
        criticality: str = "high",
    ) -> None:
        """Add a service dependency."""
        dep = ServiceDependency(
            source_service=source,
            target_service=target,
            dependency_type=dep_type,
            criticality=criticality,
        )
        self.registry.add_dependency(dep)

    async def make_fleet_decision(
        self,
        service_id: str,
        predicted_issue: str,
        confidence: float,
    ) -> Optional[FleetDecision]:
        """Make an autonomous decision for a service."""
        if not (service := self.registry.get_service(service_id)):
            return None

        # Analyze impact before making decision
        impact = self.analyzer.analyze_failure_impact(service_id)

        # Determine decision scope
        scope = (
            "fleet" if impact["impact_level"] in ["high", "medium"]
            else "dependency" if impact["impact_level"] == "low"
            else "service"
        )

        # Determine action
        action = self._determine_action(service, predicted_issue)

        decision = FleetDecision(
            decision_id=f"dec_{service_id}_{int(datetime.now(timezone.utc).timestamp())}",
            service_id=service_id,
            action=action,
            reason=f"Predicted: {predicted_issue}, Impact: {impact['impact_level']}",
            confidence=confidence,
            scope=scope,
            timestamp=datetime.now(timezone.utc),
        )

        self.decisions.append(decision)
        return decision

    def _determine_action(self, service: ServiceMetrics, issue: str) -> str:
        """Determine appropriate action for a service."""
        if "cpu" in issue.lower():
            if service.cpu_percent > 80:
                return "scale_horizontally"
            return "optimize_cpu"
        elif "memory" in issue.lower():
            if service.memory_percent > 85:
                return "scale_horizontally"
            return "optimize_memory"
        elif "latency" in issue.lower():
            return "scale_horizontally"
        elif "error" in issue.lower():
            return "restart_with_validation"
        else:
            return "monitor_closely"

    async def execute_decision(
        self, decision: FleetDecision
    ) -> Dict[str, Any]:
        """Execute a fleet decision."""
        result = {
            "decision_id": decision.decision_id,
            "action": decision.action,
            "scope": decision.scope,
            "status": "executing",
        }

        # Simulate execution
        await asyncio.sleep(0.1)

        if decision.scope == "service":
            result["status"] = "success"
            result["affected_services"] = 1
        elif decision.scope == "dependency":
            result["status"] = "success"
            result["affected_services"] = 3
        else:  # fleet
            result["status"] = "success"
            result["affected_services"] = 10

        decision.executed = True
        decision.result = result["status"]

        return result

    def get_orchestration_status(self) -> Dict[str, Any]:
        """Get current orchestration status."""
        return {
            "total_services": len(self.registry.services),
            "healthy": len(self.registry.get_healthy_services()),
            "unhealthy": len(self.registry.get_unhealthy_services()),
            "fleet_health": self.registry.get_fleet_health_score(),
            "total_dependencies": len(self.registry.dependencies),
            "bottlenecks": self.analyzer.find_bottlenecks(),
            "vulnerable_paths": len(self.analyzer.find_vulnerable_paths()),
            "total_decisions": len(self.decisions),
            "decisions_executed": sum(1 for d in self.decisions if d.executed),
            "uptime_seconds": (
                datetime.now(timezone.utc) - self.start_time
            ).total_seconds(),
        }


# Example usage
if __name__ == "__main__":

    async def main():
        print("[MULTI-SERVICE ORCHESTRATION] Demo")
        print("=" * 60)

        orchestrator = MultiServiceOrchestrator()

        # Simulate fleet services
        services = [
            {"id": "api-1", "type": "api", "status": "healthy", "cpu": 45, "memory": 60, "latency": 25, "error_rate": 0.001, "throughput": 5000},
            {"id": "worker-1", "type": "worker", "status": "healthy", "cpu": 65, "memory": 55, "latency": 50, "error_rate": 0.002, "throughput": 1000},
            {"id": "cache-1", "type": "cache", "status": "healthy", "cpu": 30, "memory": 80, "latency": 5, "error_rate": 0.0, "throughput": 10000},
            {"id": "db-1", "type": "database", "status": "degraded", "cpu": 85, "memory": 90, "latency": 150, "error_rate": 0.005, "throughput": 500},
            {"id": "queue-1", "type": "queue", "status": "healthy", "cpu": 50, "memory": 40, "latency": 15, "error_rate": 0.0, "throughput": 8000},
        ]

        print("[SYNC] Fleet service metrics...")
        await orchestrator.sync_fleet_metrics(services)

        # Add dependencies
        print("[DEPS] Recording service dependencies...")
        orchestrator.add_dependency("api-1", "db-1", "direct", "critical")
        orchestrator.add_dependency("api-1", "cache-1", "direct", "high")
        orchestrator.add_dependency("worker-1", "queue-1", "direct", "high")
        orchestrator.add_dependency("worker-1", "db-1", "direct", "critical")
        orchestrator.add_dependency("cache-1", "db-1", "indirect", "medium")

        # Analyze fleet
        print("\n[ANALYSIS] Fleet health and dependencies:")
        status = orchestrator.get_orchestration_status()
        print(f"   Total services: {status['total_services']}")
        print(f"   Healthy: {status['healthy']}")
        print(f"   Unhealthy: {status['unhealthy']}")
        print(f"   Fleet health: {status['fleet_health']:.1%}")
        print(f"   Bottlenecks: {', '.join(status['bottlenecks']) or 'none'}")
        print(f"   Vulnerable paths: {status['vulnerable_paths']}")

        # Make autonomous decisions
        print("\n[DECISIONS] Making fleet-level decisions...")
        decision1 = await orchestrator.make_fleet_decision(
            "db-1", "high_cpu_load", 0.92
        )
        print(f"   Decision: {decision1.action} (scope: {decision1.scope})")

        decision2 = await orchestrator.make_fleet_decision(
            "api-1", "elevated_latency", 0.75
        )
        print(f"   Decision: {decision2.action} (scope: {decision2.scope})")

        # Execute decisions
        print("\n[EXECUTE] Executing decisions...")
        result1 = await orchestrator.execute_decision(decision1)
        print(f"   Result: {result1['action']} ({result1['status']})")

        result2 = await orchestrator.execute_decision(decision2)
        print(f"   Result: {result2['action']} ({result2['status']})")

        # Final status
        print("\n[STATUS] Final orchestration status:")
        final_status = orchestrator.get_orchestration_status()
        print(f"   Total decisions: {final_status['total_decisions']}")
        print(f"   Decisions executed: {final_status['decisions_executed']}")
        print(f"   Fleet uptime: {final_status['uptime_seconds']:.1f}s")

        print("\n✅ Multi-Service Orchestration Demo Complete")

    asyncio.run(main())
