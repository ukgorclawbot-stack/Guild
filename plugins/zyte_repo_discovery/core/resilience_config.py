"""3-layer resilience configuration for Zyte repository discovery plugin.

Configuration layers (in order of precedence):
1. Plugin-specific tuning (environment-aware, loaded from config.yaml or env vars)
2. Environment-aware overrides (dev/staging/prod specific settings)
3. Generic templates as baseline (ResilienceConfig defaults for API plugins)

This approach allows:
- Production to be conservative (longer timeouts, more retries)
- Development to fail fast (shorter timeouts, fewer retries)
- Plugin-specific tuning based on observed behavior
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


class ZyteResilienceConfiguration:
    """3-layer configuration management for Zyte plugin resilience."""

    def __init__(self):
        """Initialize configuration with defaults."""
        self.environment = self._detect_environment()
        logger.info(f"Zyte plugin configuration initialized for {self.environment}")

    @staticmethod
    def _detect_environment() -> Environment:
        """Detect deployment environment from env vars.

        Returns:
            Environment enum value
        """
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
    # LAYER 3: Generic Templates (Baseline for All API Plugins)
    # ============================================================================

    @staticmethod
    def get_generic_api_template() -> ResilienceConfig:
        """Generic baseline configuration for API plugins.

        Returns:
            ResilienceConfig with API-appropriate defaults
        """
        return ResilienceConfig(
            # Retry strategy (exponential backoff, in seconds)
            max_retries=3,
            initial_backoff_seconds=0.5,  # 500 ms
            max_backoff_seconds=10.0,  # 10 seconds
            backoff_multiplier=2.0,
            # Timeouts (API operations typically quick, in seconds)
            timeout_seconds=30.0,  # 30 seconds
            circuit_breaker_threshold=5,  # Fail after 5 consecutive errors
            circuit_breaker_timeout_seconds=60,  # 1 minute before retry
            # Fallback strategy
            fallback_mode="graceful_degradation",
            enable_policy_gates=True,
            enable_observability=True,
        )

    # ============================================================================
    # LAYER 2: Environment-Aware Overrides
    # ============================================================================

    def get_environment_config(self) -> ResilienceConfig:
        """Get environment-specific configuration overrides.

        Returns:
            ResilienceConfig with environment-specific tuning
        """
        base = self.get_generic_api_template()

        if self.environment == Environment.PRODUCTION:
            logger.debug("Applying PRODUCTION resilience configuration")
            return ResilienceConfig(
                # Production is conservative - longer timeouts, more retries
                max_retries=4,
                initial_backoff_seconds=1.0,
                max_backoff_seconds=30.0,
                backoff_multiplier=2.0,
                timeout_seconds=60.0,  # 60 seconds (Zyte can be slow)
                circuit_breaker_threshold=10,  # More tolerance
                circuit_breaker_timeout_seconds=120,  # 2 minutes
                fallback_mode="graceful_degradation",
                enable_policy_gates=True,
                enable_observability=True,
            )

        elif self.environment == Environment.STAGING:
            logger.debug("Applying STAGING resilience configuration")
            return ResilienceConfig(
                # Staging is balanced
                max_retries=3,
                initial_backoff_seconds=0.75,
                max_backoff_seconds=15.0,
                backoff_multiplier=2.0,
                timeout_seconds=45.0,  # 45 seconds
                circuit_breaker_threshold=7,
                circuit_breaker_timeout_seconds=90,  # 1.5 minutes
                fallback_mode="graceful_degradation",
                enable_policy_gates=True,
                enable_observability=True,
            )

        else:  # DEVELOPMENT
            logger.debug("Applying DEVELOPMENT resilience configuration")
            return ResilienceConfig(
                # Development fails fast for faster iteration
                max_retries=2,
                initial_backoff_seconds=0.25,
                max_backoff_seconds=5.0,
                backoff_multiplier=2.0,
                timeout_seconds=20.0,  # 20 seconds
                circuit_breaker_threshold=3,  # Fail faster
                circuit_breaker_timeout_seconds=30,  # 30 seconds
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

        Applies Zyte-specific adjustments on top of environment config.

        Args:
            config_overrides: Optional overrides from config.yaml or env vars

        Returns:
            Final ResilienceConfig with all layers applied
        """
        base = self.get_environment_config()
        config_overrides = config_overrides or {}

        logger.debug(
            f"Applying plugin-specific tuning with overrides: {list(config_overrides.keys())}"
        )

        # Zyte-specific adjustments
        zyte_config = ResilienceConfig(
            # Zyte API is generally reliable but can be slow on initial requests
            max_retries=config_overrides.get("max_retries", base.max_retries),
            # Zyte requests often take longer due to browser automation
            timeout_seconds=config_overrides.get(
                "timeout_seconds",
                max(base.timeout_seconds, 60.0),  # At least 60 seconds for Zyte
            ),
            # Zyte has strict rate limiting - higher threshold before circuit break
            circuit_breaker_threshold=config_overrides.get(
                "circuit_breaker_threshold",
                max(base.circuit_breaker_threshold, 10),
            ),
            # Give Zyte plenty of time to recover from rate limits
            circuit_breaker_timeout_seconds=config_overrides.get(
                "circuit_breaker_timeout_seconds",
                max(base.circuit_breaker_timeout_seconds, 120),
            ),
            # Backoff strategy for rate limiting
            initial_backoff_seconds=config_overrides.get(
                "initial_backoff_seconds", base.initial_backoff_seconds
            ),
            max_backoff_seconds=config_overrides.get(
                "max_backoff_seconds", base.max_backoff_seconds
            ),
            backoff_multiplier=config_overrides.get(
                "backoff_multiplier", base.backoff_multiplier
            ),
            # Fallback to cache or safe defaults
            fallback_mode=config_overrides.get(
                "fallback_mode",
                "graceful_degradation",
            ),
            enable_policy_gates=config_overrides.get("enable_policy_gates", True),
            enable_observability=config_overrides.get("enable_observability", True),
        )

        logger.info(
            f"Zyte plugin resilience config: retries={zyte_config.max_retries}, "
            f"timeout={zyte_config.timeout_seconds}s, "
            f"circuit_breaker={zyte_config.circuit_breaker_threshold}"
        )

        return zyte_config

    @staticmethod
    def get_zyte_client_config(
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Get configuration specifically for ZyteClient initialization.

        Args:
            config_overrides: Optional overrides from config.yaml

        Returns:
            Dictionary with ZyteClient configuration
        """
        config_overrides = config_overrides or {}

        return {
            "timeout": config_overrides.get("timeout", 30),  # seconds
            "retries": config_overrides.get("retries", 3),
            "api_key": os.getenv("ZYTE_API_KEY"),
        }

    @staticmethod
    def get_discovery_service_config(
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Get configuration for RepositoryDiscoveryService.

        Args:
            config_overrides: Optional overrides from config.yaml

        Returns:
            Dictionary with RepositoryDiscoveryService configuration
        """
        config_overrides = config_overrides or {}

        return {
            "zyte": ZyteResilienceConfiguration.get_zyte_client_config(
                config_overrides.get("zyte", {})
            ),
            "analysis": {
                "fit_score_weights": config_overrides.get("analysis", {}).get(
                    "fit_score_weights"
                ),
            },
            "caching": {
                "db_path": config_overrides.get("caching", {}).get(
                    "db_path",
                    "artifacts/zyte_discovery.db",
                ),
                "cache_ttl_days": config_overrides.get("caching", {}).get(
                    "cache_ttl_days", 30
                ),
            },
        }


def create_zyte_resilience_config(
    env: Optional[str] = None,
    config_overrides: Optional[Dict[str, Any]] = None,
) -> ResilienceConfig:
    """Factory function to create Zyte plugin resilience configuration.

    Applies all 3 configuration layers and returns final config.

    Args:
        env: Optional environment override (development/staging/production)
        config_overrides: Optional plugin-specific overrides

    Returns:
        Final ResilienceConfig ready for use with stability framework
    """
    config = ZyteResilienceConfiguration()

    if env:
        try:
            config.environment = Environment(env.lower())
        except ValueError:
            logger.warning(f"Invalid environment '{env}', using auto-detected")

    return config.get_plugin_specific_config(config_overrides)


__all__ = [
    "ZyteResilienceConfiguration",
    "Environment",
    "create_zyte_resilience_config",
]
