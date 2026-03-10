"""
Application Deployment - Deploy applications with versioning and rollback.
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult as ManagerHealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class DeploymentStatus(Enum):
    """Status of deployment."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class HealthCheckStatus(Enum):
    """Health check result."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class DeploymentConfig:
    """Configuration for deployment."""

    app_name: str
    version: str
    environment: str  # dev, staging, prod
    replicas: int = 1
    max_surge: int = 1
    max_unavailable: int = 0
    health_check_interval: int = 5
    health_check_timeout: int = 10
    rollback_on_failure: bool = True


@dataclass
class HealthCheckResult:
    """Result of health check."""

    status: HealthCheckStatus
    timestamp: datetime
    response_time: float
    error_message: str = ""
    endpoint: str = ""


@dataclass
class DeploymentVersion:
    """Single deployment version."""

    version_id: str
    version: str
    timestamp: datetime
    config: DeploymentConfig
    status: DeploymentStatus = DeploymentStatus.PENDING
    health_checks: List[HealthCheckResult] = field(default_factory=list)
    error_message: str = ""
    rolled_back_from: Optional[str] = None


class DeploymentManager(LifecycleStateMixin):
    """Manage application deployments with versioning and rollback."""

    def __init__(self, app_name: str, max_versions: int = 10):
        """Initialize deployment manager."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.app_name = app_name
        self.max_versions = max_versions
        self._versions: Dict[str, DeploymentVersion] = {}
        self._active_version: Optional[str] = None
        self._deployment_history: List[str] = []
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        failed_count = sum(
            1 for v in self._versions.values() if v.status == DeploymentStatus.FAILED
        )
        health_status = HealthStatus.DEGRADED if failed_count > 0 else HealthStatus.HEALTHY
        payload = (
            StatusPayloadBuilder(service_name="DeploymentManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("deployment_versions", len(self._versions))
            .with_metric("history_count", len(self._deployment_history))
            .with_metric("has_active_version", self._active_version is not None)
            .with_metric("failed_deployments", failed_count)
            .build()
        )
        payload["type"] = "DeploymentManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> ManagerHealthCheckResult:
        failed_count = sum(
            1 for v in self._versions.values() if v.status == DeploymentStatus.FAILED
        )
        checks = {
            "version_store_accessible": isinstance(self._versions, dict),
            "history_accessible": isinstance(self._deployment_history, list),
            "max_versions_valid": self.max_versions > 0,
            "no_failed_deployments": failed_count == 0,
        }
        is_healthy = (
            checks["version_store_accessible"]
            and checks["history_accessible"]
            and checks["max_versions_valid"]
        )
        status = HealthStatus.HEALTHY if failed_count == 0 else HealthStatus.DEGRADED
        return ManagerHealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"DeploymentManager tracking {len(self._versions)} deployment version(s)",
            checks=checks,
        )

    def create_deployment(self, config: DeploymentConfig) -> str:
        """Create new deployment."""
        version_id = str(uuid.uuid4())
        deployment = DeploymentVersion(
            version_id=version_id,
            version=config.version,
            timestamp=datetime.now(),
            config=config,
        )
        self._versions[version_id] = deployment
        return version_id

    def start_deployment(self, version_id: str) -> bool:
        """Start deployment process."""
        if version_id in self._versions:
            self._versions[version_id].status = DeploymentStatus.IN_PROGRESS
            return True
        return False

    def complete_deployment(self, version_id: str) -> bool:
        """Mark deployment as complete."""
        if version_id in self._versions:
            self._versions[version_id].status = DeploymentStatus.SUCCESS
            self._active_version = version_id
            self._deployment_history.append(version_id)
            if len(self._deployment_history) > self.max_versions:
                old_id = self._deployment_history.pop(0)
                del self._versions[old_id]
            return True
        return False

    def fail_deployment(self, version_id: str, error: str) -> bool:
        """Mark deployment as failed."""
        if version_id in self._versions:
            self._versions[version_id].status = DeploymentStatus.FAILED
            self._versions[version_id].error_message = error
            return True
        return False

    def record_health_check(self, version_id: str, result: HealthCheckResult) -> bool:
        """Record health check result."""
        if version_id in self._versions:
            self._versions[version_id].health_checks.append(result)
            return True
        return False

    def get_deployment(self, version_id: str) -> Optional[DeploymentVersion]:
        """Get deployment version."""
        return self._versions.get(version_id)

    def get_active_deployment(self) -> Optional[DeploymentVersion]:
        """Get currently active deployment."""
        if self._active_version:
            return self._versions.get(self._active_version)
        return None

    def get_deployment_history(self) -> List[DeploymentVersion]:
        """Get deployment history in reverse order."""
        result = []
        for version_id in reversed(self._deployment_history):
            if version_id in self._versions:
                result.append(self._versions[version_id])
        return result

    def rollback_deployment(self, steps_back: int = 1) -> bool:
        """Rollback to previous deployment."""
        if len(self._deployment_history) < steps_back + 1:
            return False
        current_version_id = self._active_version
        target_idx = len(self._deployment_history) - steps_back - 1
        target_version_id = self._deployment_history[target_idx]

        if target_version_id in self._versions:
            current_deployment = self._versions.get(current_version_id)
            if current_deployment:
                current_deployment.status = DeploymentStatus.ROLLED_BACK

            target_deployment = self._versions[target_version_id]
            target_deployment.status = DeploymentStatus.SUCCESS
            target_deployment.rolled_back_from = current_version_id
            self._active_version = target_version_id
            return True
        return False

    def get_latest_health_status(self, version_id: str) -> Optional[HealthCheckStatus]:
        """Get latest health check status."""
        deployment = self._versions.get(version_id)
        if deployment and deployment.health_checks:
            return deployment.health_checks[-1].status
        return None

    def is_healthy(self, version_id: str) -> bool:
        """Check if deployment is healthy."""
        status = self.get_latest_health_status(version_id)
        return status == HealthCheckStatus.HEALTHY

    def get_deployment_metrics(self, version_id: str) -> Dict[str, Any]:
        """Get deployment metrics."""
        deployment = self.get_deployment(version_id)
        if not deployment:
            return {}

        health_checks = deployment.health_checks
        avg_response_time = (
            sum(hc.response_time for hc in health_checks) / len(health_checks)
            if health_checks
            else 0
        )

        healthy_count = sum(
            1 for hc in health_checks if hc.status == HealthCheckStatus.HEALTHY
        )

        return {
            "version": deployment.version,
            "status": deployment.status.value,
            "total_health_checks": len(health_checks),
            "healthy_checks": healthy_count,
            "avg_response_time": avg_response_time,
            "uptime_percentage": (
                (healthy_count / len(health_checks) * 100) if health_checks else 0
            ),
        }
