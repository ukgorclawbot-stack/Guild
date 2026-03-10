"""Environment-Specific Configuration Module (AAS-257).

Manages environment-specific configurations (dev, staging, prod) with inheritance,
validation, and runtime environment detection.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional, List, Callable
from pathlib import Path
import json
from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class EnvironmentType(Enum):
    """Supported environment types."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"


@dataclass
class EnvironmentVariable:
    """Environment variable specification."""

    name: str
    required: bool = False
    default: Optional[Any] = None
    env_key: Optional[str] = None
    description: str = ""
    validator: Optional[Callable] = None

    def get_value(self) -> Optional[Any]:
        """Get environment variable value."""
        import os

        key = self.env_key or self.name
        value = os.getenv(key, self.default)

        if self.required and value is None:
            raise ValueError(f"Required environment variable '{key}' not set")

        if value is not None and self.validator:
            if not self.validator(value):
                raise ValueError(f"Invalid value for '{key}': {value}")

        return value


@dataclass
class EnvironmentConfig:
    """Configuration for an environment."""

    name: EnvironmentType
    debug: bool = False
    log_level: str = "INFO"
    timeout_seconds: int = 30
    max_retries: int = 3
    features: Dict[str, bool] = field(default_factory=dict)
    services: Dict[str, str] = field(default_factory=dict)
    secrets: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    parent_env: Optional["EnvironmentConfig"] = None

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value with inheritance."""
        # Check current level
        if hasattr(self, key):
            return getattr(self, key)

        # Check parent
        if self.parent_env:
            return self.parent_env.get(key, default)

        return default

    def merge(self, other: "EnvironmentConfig") -> "EnvironmentConfig":
        """Merge with another config."""
        merged = EnvironmentConfig(
            name=self.name,
            debug=other.debug if other.debug else self.debug,
            log_level=other.log_level if other.log_level != "INFO" else self.log_level,
            timeout_seconds=(
                other.timeout_seconds
                if other.timeout_seconds != 30
                else self.timeout_seconds
            ),
            max_retries=(
                other.max_retries if other.max_retries != 3 else self.max_retries
            ),
            features={**self.features, **other.features},
            services={**self.services, **other.services},
            secrets={**self.secrets, **other.secrets},
            metadata={**self.metadata, **other.metadata},
            parent_env=self,
        )
        return merged

    def validate(self) -> bool:
        """Validate configuration."""
        try:
            # Validate timeout
            if self.timeout_seconds < 1:
                return False

            # Validate retries
            if self.max_retries < 0:
                return False

            # Validate log level
            valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
            if self.log_level not in valid_levels:
                return False

            return True
        except Exception as e:
            logger.error(f"Validation error: {e}")
            return False


@dataclass
class EnvironmentStats:
    """Statistics for environment configuration."""

    current_environment: EnvironmentType
    loaded_at: datetime
    config_sources: List[str]
    variable_count: int
    overrides_count: int
    validation_passed: bool


class EnvironmentManager(LifecycleStateMixin):
    """Manages environment-specific configurations."""

    def __init__(self, config_dir: Optional[str] = None):
        """Initialize environment manager.

        Args:
            config_dir: Directory containing environment config files
        """
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.config_dir = Path(config_dir or "./config")
        self._current_env: Optional[EnvironmentConfig] = None
        self._env_type: Optional[EnvironmentType] = None
        self._configs: Dict[EnvironmentType, EnvironmentConfig] = {}
        self._overrides: Dict[str, Any] = {}
        self._loaded_at: Optional[datetime] = None
        self._config_sources: List[str] = []
        self._handlers: List[Callable] = []
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        is_loaded = self._current_env is not None
        health_status = HealthStatus.HEALTHY if is_loaded else HealthStatus.DEGRADED
        payload = (
            StatusPayloadBuilder(service_name="EnvironmentManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("config_count", len(self._configs))
            .with_metric("override_count", len(self._overrides))
            .with_metric("handler_count", len(self._handlers))
            .with_metric("environment_loaded", is_loaded)
            .build()
        )
        payload["type"] = "EnvironmentManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "config_dir_accessible": isinstance(self.config_dir, Path),
            "configs_registry_accessible": isinstance(self._configs, dict),
            "overrides_registry_accessible": isinstance(self._overrides, dict),
            "current_env_valid": self._current_env is None
            or isinstance(self._current_env, EnvironmentConfig),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"EnvironmentManager loaded={self._current_env is not None}",
            checks=checks,
        )

    def detect_environment(self) -> EnvironmentType:
        """Detect current environment from environment variables."""
        import os

        env_str = os.getenv("APP_ENV", "development").lower()

        try:
            return EnvironmentType[env_str.upper()]
        except KeyError:
            logger.warning(
                f"Unknown environment '{env_str}', defaulting to DEVELOPMENT"
            )
            return EnvironmentType.DEVELOPMENT

    async def load_environment(
        self, env_type: Optional[EnvironmentType] = None
    ) -> bool:
        """Load environment configuration.

        Args:
            env_type: Environment type to load (auto-detect if None)

        Returns:
            True if loaded successfully
        """
        try:
            if env_type is None:
                env_type = self.detect_environment()

            self._env_type = env_type

            # Load base config
            config_file = self.config_dir / f"{env_type.value}.json"
            if config_file.exists():
                with open(config_file) as f:
                    config_data = json.load(f)
                self._configs[env_type] = self._parse_config(env_type, config_data)
                self._config_sources.append(str(config_file))

            # Load overrides
            overrides_file = self.config_dir / f"{env_type.value}.overrides.json"
            if overrides_file.exists():
                with open(overrides_file) as f:
                    self._overrides = json.load(f)
                self._config_sources.append(str(overrides_file))

            # Apply overrides
            if env_type in self._configs:
                self._current_env = self._apply_overrides(self._configs[env_type])

            self._loaded_at = datetime.now()
            logger.info(f"Environment '{env_type.value}' loaded successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to load environment: {e}")
            return False

    def _parse_config(
        self, env_type: EnvironmentType, data: Dict[str, Any]
    ) -> EnvironmentConfig:
        """Parse configuration from dictionary."""
        return EnvironmentConfig(
            name=env_type,
            debug=data.get("debug", False),
            log_level=data.get("log_level", "INFO"),
            timeout_seconds=data.get("timeout_seconds", 30),
            max_retries=data.get("max_retries", 3),
            features=data.get("features", {}),
            services=data.get("services", {}),
            secrets=data.get("secrets", {}),
            metadata=data.get("metadata", {}),
        )

    def _apply_overrides(self, config: EnvironmentConfig) -> EnvironmentConfig:
        """Apply overrides to configuration."""
        for key, value in self._overrides.items():
            if hasattr(config, key):
                setattr(config, key, value)
        return config

    def get_config(self) -> Optional[EnvironmentConfig]:
        """Get current environment configuration."""
        return self._current_env

    def get_value(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        if self._current_env:
            return self._current_env.get(key, default)
        return default

    def set_override(self, key: str, value: Any) -> None:
        """Set configuration override."""
        self._overrides[key] = value
        if self._current_env:
            setattr(self._current_env, key, value)

    def is_feature_enabled(self, feature: str) -> bool:
        """Check if feature is enabled."""
        if self._current_env:
            return self._current_env.features.get(feature, False)
        return False

    def get_service_url(self, service: str) -> Optional[str]:
        """Get service URL."""
        if self._current_env:
            return self._current_env.services.get(service)
        return None

    def validate(self) -> bool:
        """Validate current configuration."""
        if self._current_env:
            return self._current_env.validate()
        return False

    def get_stats(self) -> EnvironmentStats:
        """Get environment statistics."""
        return EnvironmentStats(
            current_environment=self._env_type or EnvironmentType.DEVELOPMENT,
            loaded_at=self._loaded_at or datetime.now(),
            config_sources=self._config_sources,
            variable_count=len(self._overrides),
            overrides_count=len(self._overrides),
            validation_passed=self.validate(),
        )

    def register_change_handler(self, handler: Callable) -> None:
        """Register handler for configuration changes."""
        self._handlers.append(handler)

    def _notify_handlers(self, key: str, old_value: Any, new_value: Any) -> None:
        """Notify handlers of configuration change."""
        for handler in self._handlers:
            try:
                if callable(handler):
                    handler(key, old_value, new_value)
            except Exception as e:
                logger.error(f"Handler error: {e}")

    def export_config(
        self, output_file: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Export configuration to dictionary or file."""
        if not self._current_env:
            return None

        config_dict = {
            "name": self._current_env.name.value,
            "debug": self._current_env.debug,
            "log_level": self._current_env.log_level,
            "timeout_seconds": self._current_env.timeout_seconds,
            "max_retries": self._current_env.max_retries,
            "features": self._current_env.features,
            "services": self._current_env.services,
            "metadata": self._current_env.metadata,
        }

        if output_file:
            with open(output_file, "w") as f:
                json.dump(config_dict, f, indent=2)

        return config_dict

    def get_environment_type(self) -> Optional[EnvironmentType]:
        """Get current environment type."""
        return self._env_type
