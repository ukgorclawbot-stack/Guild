"""Validation environment management for recursive improvements."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class ValidationEnvironment:
    """Isolated environment for validation tests."""

    environment_id: str
    environment_type: str
    baseline_state: Dict[str, Any]
    test_configuration: Dict[str, Any]
    performance_metrics: List[str]
    validation_tasks: List[Dict[str, Any]]
    created_timestamp: datetime
    status: str = "active"


class ValidationEnvironmentManager(BaseComponent):
    """Creates and manages validation environments."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("validation_environment_manager", config)
        self.environment_limit = self.config.get("environment_limit", 10)
        self.default_metrics = self.config.get(
            "default_metrics", ["accuracy", "stability", "efficiency"]
        )
        self._environments: Dict[str, ValidationEnvironment] = {}

    def initialize(self) -> None:
        """Initialize environment manager."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for ValidationEnvironmentManager")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if self.environment_limit < 1:
            self.logger.error("environment_limit must be >= 1")
            return False
        if not self.default_metrics:
            self.logger.error("default_metrics must not be empty")
            return False
        return True

    def create_environment(
        self,
        environment_id: str,
        baseline_state: Dict[str, Any],
        test_configuration: Optional[Dict[str, Any]] = None,
        performance_metrics: Optional[List[str]] = None,
        validation_tasks: Optional[List[Dict[str, Any]]] = None,
        environment_type: str = "isolated",
    ) -> ValidationEnvironment:
        """Create a new validation environment."""
        if len(self._environments) >= self.environment_limit:
            self._evict_oldest_environment()

        environment = ValidationEnvironment(
            environment_id=environment_id,
            environment_type=environment_type,
            baseline_state=baseline_state,
            test_configuration=test_configuration or {},
            performance_metrics=performance_metrics or list(self.default_metrics),
            validation_tasks=validation_tasks or [],
            created_timestamp=datetime.now(),
        )
        self._environments[environment_id] = environment
        return environment

    def get_environment(self, environment_id: str) -> Optional[ValidationEnvironment]:
        """Retrieve a validation environment."""
        return self._environments.get(environment_id)

    def release_environment(self, environment_id: str) -> None:
        """Release a validation environment."""
        environment = self._environments.pop(environment_id, None)
        if environment:
            environment.status = "released"

    def list_environments(self) -> List[ValidationEnvironment]:
        """List active environments."""
        return list(self._environments.values())

    def get_status(self) -> Dict[str, Any]:
        """Return status for environment manager."""
        return {
            "active_environments": len(self._environments),
            "environment_limit": self.environment_limit,
            "default_metrics": list(self.default_metrics),
        }

    def _evict_oldest_environment(self) -> None:
        oldest_id = None
        oldest_timestamp = None
        for env_id, env in self._environments.items():
            if oldest_timestamp is None or env.created_timestamp < oldest_timestamp:
                oldest_timestamp = env.created_timestamp
                oldest_id = env_id
        if oldest_id is not None:
            self.release_environment(oldest_id)
