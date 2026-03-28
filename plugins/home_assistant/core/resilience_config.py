"""3-layer resilience configuration for Home Assistant plugin.

Configuration layers (in order of precedence):
1. Plugin-specific tuning (environment-aware)
2. Environment-aware overrides (dev/staging/prod)
3. Generic templates as baseline
"""

from typing import Dict, Any, Optional
from enum import Enum
from loguru import logger
import os
from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Deployment environment."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class HomeAssistantResilienceConfiguration:
    """3-layer configuration management for Home Assistant plugin resilience."""

    def __init__(self):
        """Initialize configuration with defaults."""
        self.environment = self._detect_environment()
        logger.info(
            f"Home Assistant plugin configuration initialized for {self.environment}"
        )

    @staticmethod
    def _detect_environment() -> Environment:
        """Detect deployment environment from env vars."""
        env_name = os.getenv("ENVIRONMENT", "development")
        if env_name is None:
            env_name = "development"
        env_name = env_name.lower()

        try:
            return Environment(env_name)
        except ValueError:
            logger.warning(
                f"Unknown environment '{env_name}', defaulting to development"
            )
            return Environment.DEVELOPMENT

    # ============================================================================
    # LAYER 3: Generic Templates (Baseline)
    # ============================================================================

    @staticmethod
    def get_generic_local_api_template() -> ResilienceConfig:
        """Generic baseline for local API plugins (Home Assistant is usually local).

        Returns:
            ResilienceConfig with local-appropriate defaults
        """
        return ResilienceConfig(
            # Local APIs typically respond faster
            max_retries=3,
            initial_backoff_seconds=0.3,  # 300 ms
            max_backoff_seconds=5.0,  # 5 seconds
            backoff_multiplier=2.0,
            # Local timeout shorter than remote APIs
            timeout_seconds=15.0,  # 15 seconds
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=60,  # 1 minute
            fallback_mode="graceful_degradation",
            enable_policy_gates=True,
            enable_observability=True,
        )

    # ============================================================================
    # LAYER 2: Environment-Aware Overrides
    # ============================================================================

    def get_environment_config(self) -> ResilienceConfig:
        """Get environment-specific configuration overrides."""
        base = self.get_generic_local_api_template()

        if self.environment == Environment.PRODUCTION:
            logger.debug("Applying PRODUCTION resilience configuration")
            return ResilienceConfig(
                # Production: more conservative
                max_retries=4,
                initial_backoff_seconds=0.5,
                max_backoff_seconds=10.0,
                backoff_multiplier=2.0,
                timeout_seconds=20.0,  # 20 seconds
                circuit_breaker_threshold=8,  # More tolerance
                circuit_breaker_timeout_seconds=120,  # 2 minutes
                fallback_mode="graceful_degradation",
                enable_policy_gates=True,
                enable_observability=True,
            )

        elif self.environment == Environment.STAGING:
            logger.debug("Applying STAGING resilience configuration")
            return ResilienceConfig(
                max_retries=3,
                initial_backoff_seconds=0.4,
                max_backoff_seconds=7.0,
                backoff_multiplier=2.0,
                timeout_seconds=18.0,
                circuit_breaker_threshold=6,
                circuit_breaker_timeout_seconds=90,
                fallback_mode="graceful_degradation",
                enable_policy_gates=True,
                enable_observability=True,
            )

        else:  # DEVELOPMENT
            logger.debug("Applying DEVELOPMENT resilience configuration")
            return ResilienceConfig(
                # Development: fail fast
                max_retries=2,
                initial_backoff_seconds=0.1,
                max_backoff_seconds=2.0,
                backoff_multiplier=2.0,
                timeout_seconds=10.0,  # 10 seconds
                circuit_breaker_threshold=3,
                circuit_breaker_timeout_seconds=30,
                fallback_mode="graceful_degradation",
                enable_policy_gates=True,
                enable_observability=True,
            )

    # ============================================================================
    # LAYER 1: Plugin-Specific Tuning
    # ============================================================================

    def get_plugin_specific_config(
        self,
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> ResilienceConfig:
        """Get plugin-specific configuration tuning.

        Home Assistant-specific adjustments:
        - Generally local/fast (shorter timeouts)
        - But can be slow if accessing remote instances
        - Entity state queries are usually quick
        - Service calls may take longer (device response time)

        Args:
            config_overrides: Optional overrides from config.yaml

        Returns:
            Final ResilienceConfig with all layers applied
        """
        base = self.get_environment_config()
        config_overrides = config_overrides or {}

        logger.debug(
            f"Applying plugin-specific tuning with overrides: {list(config_overrides.keys())}"
        )

        ha_config = ResilienceConfig(
            max_retries=config_overrides.get("max_retries", base.max_retries),
            # Home Assistant typically local - use base timeout
            timeout_seconds=config_overrides.get(
                "timeout_seconds",
                base.timeout_seconds,
            ),
            circuit_breaker_threshold=config_overrides.get(
                "circuit_breaker_threshold",
                base.circuit_breaker_threshold,
            ),
            circuit_breaker_timeout_seconds=config_overrides.get(
                "circuit_breaker_timeout_seconds",
                base.circuit_breaker_timeout_seconds,
            ),
            initial_backoff_seconds=config_overrides.get(
                "initial_backoff_seconds", base.initial_backoff_seconds
            ),
            max_backoff_seconds=config_overrides.get(
                "max_backoff_seconds", base.max_backoff_seconds
            ),
            backoff_multiplier=config_overrides.get(
                "backoff_multiplier", base.backoff_multiplier
            ),
            fallback_mode=config_overrides.get(
                "fallback_mode",
                "graceful_degradation",
            ),
            enable_policy_gates=config_overrides.get("enable_policy_gates", True),
            enable_observability=config_overrides.get("enable_observability", True),
        )

        logger.info(
            f"Home Assistant plugin resilience config: retries={ha_config.max_retries}, "
            f"timeout={ha_config.timeout_seconds}s, "
            f"circuit_breaker={ha_config.circuit_breaker_threshold}"
        )

        return ha_config

    @staticmethod
    def get_connector_config(
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Get configuration for HomeAssistantConnector.

        Args:
            config_overrides: Optional overrides

        Returns:
            Dictionary with connector configuration
        """
        config_overrides = config_overrides or {}

        return {
            "base_url": os.getenv("HOME_ASSISTANT_URL", "http://localhost:8123"),
            "token": os.getenv("HOME_ASSISTANT_TOKEN", ""),
            "timeout": config_overrides.get("timeout", 15),
        }


def create_ha_resilience_config(
    env: Optional[str] = None,
    config_overrides: Optional[Dict[str, Any]] = None,
) -> ResilienceConfig:
    """Factory function to create Home Assistant plugin resilience configuration.

    Args:
        env: Optional environment override
        config_overrides: Optional plugin-specific overrides

    Returns:
        Final ResilienceConfig ready for use
    """
    config = HomeAssistantResilienceConfiguration()

    if env:
        try:
            config.environment = Environment(env.lower())
        except ValueError:
            logger.warning(f"Invalid environment '{env}', using auto-detected")

    return config.get_plugin_specific_config(config_overrides)


__all__ = [
    "HomeAssistantResilienceConfiguration",
    "Environment",
    "create_ha_resilience_config",
]
