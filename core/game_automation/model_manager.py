"""Model manager for game automation (GAM-compatible)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)
from .types import ModelMetadata, PerformanceFeedback


class ModelManager(LifecycleStateMixin):
    """Manage model deployment, routing, and lifecycle transitions."""

    def __init__(self) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.deployments: Dict[str, Dict[str, Any]] = {}
        self.version_registry: Dict[str, Dict[str, ModelMetadata]] = {}
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, object]:
        payload = (
            StatusPayloadBuilder(service_name="ModelManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("deployments", len(self.deployments))
            .with_metric("registered_versions", len(self.version_registry))
            .build()
        )
        payload["type"] = "ModelManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "registry_ready": isinstance(self.deployments, dict),
            "version_registry_ready": isinstance(self.version_registry, dict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="ModelManager deployment registry operational",
            checks=checks,
        )

    def deploy_model(
        self, model: ModelMetadata, canary_ratio: float = 0.1
    ) -> Dict[str, Any]:
        safe = 0.0 <= canary_ratio <= 1.0
        status = "deployed" if safe else "rejected"
        deployment = {
            "model_id": model.model_id,
            "status": status,
            "canary_ratio": canary_ratio,
        }
        self.deployments[model.model_id] = deployment
        return deployment

    def should_retrain(
        self, feedback: PerformanceFeedback, threshold: float = 0.7
    ) -> bool:
        return feedback.success_rate < threshold

    def transition_model(
        self, current: ModelMetadata, new: ModelMetadata
    ) -> Dict[str, Any]:
        return {
            "from": current.model_id,
            "to": new.model_id,
            "downtime_ms": 0,
            "status": "transitioned",
        }

    def optimize_model(self, model: ModelMetadata) -> ModelMetadata:
        model.tags.append("optimized")
        return model

    def register_version(self, model: ModelMetadata) -> None:
        self.version_registry.setdefault(model.model_id, {})[model.version] = model

    def route_model(
        self, context: Dict[str, Any], models: List[ModelMetadata]
    ) -> Optional[ModelMetadata]:
        if not models:
            return None

        def _parse(version: str) -> tuple[int, ...]:
            parts = [int(p) for p in version.split(".") if p.isdigit()]
            return tuple(parts)

        return max(models, key=lambda m: _parse(m.version))

    def rollback(self, model_id: str, to_version: str) -> Optional[ModelMetadata]:
        return self.version_registry.get(model_id, {}).get(to_version)
