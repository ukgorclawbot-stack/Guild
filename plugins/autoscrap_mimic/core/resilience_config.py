"""3-layer resilience configuration for AutoScrap web scraping plugin.

Layer 3 (Baseline): Generic web scraping defaults
Layer 2 (Environment-Aware): dev/staging/prod tuning
Layer 1 (Plugin-Specific): AutoScrap-specific behavior
"""

import os
from typing import Optional, Dict, Any
from enum import Enum
from dataclasses import dataclass
from loguru import logger

from core.stability_framework import ResilienceConfig


class Environment(str, Enum):
    """Environment enumeration."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


@dataclass
class AutoScrapResilienceConfig(ResilienceConfig):
    """AutoScrap-specific resilience configuration."""

    # Web scraping specific settings
    request_batch_size: int = 10  # URLs per batch
    max_concurrent_workers: int = 5  # Parallel request workers
    respect_robots_txt: bool = True
    min_request_delay_ms: int = 100  # Minimum delay between requests to same domain
    circuit_breaker_recovery_ratio: float = 0.5  # Recovery threshold


class AutoScrapResilienceConfiguration:
    """3-layer configuration system for AutoScrap resilience."""

    def __init__(self):
        """Initialize configuration manager."""
        env_str = os.getenv("ENVIRONMENT", "development").lower()
        try:
            self.environment = Environment[env_str.upper()]
        except KeyError:
            logger.warning(f"Unknown environment: {env_str}, defaulting to development")
            self.environment = Environment.DEVELOPMENT

    @staticmethod
    def get_generic_web_scraping_template() -> AutoScrapResilienceConfig:
        """Layer 3: Generic web scraping baseline configuration.

        These defaults work for most web scraping scenarios.
        """
        return AutoScrapResilienceConfig(
            max_retries=3,
            timeout_seconds=30.0,  # Web scraping needs longer timeouts
            initial_backoff_seconds=1.0,
            max_backoff_seconds=10.0,
            backoff_multiplier=2.0,
            circuit_breaker_threshold=5,
            circuit_breaker_timeout_seconds=60,
            circuit_breaker_recovery_ratio=0.5,
            fallback_mode="graceful_degradation",
            enable_observability=True,
            request_batch_size=10,
            max_concurrent_workers=5,
            respect_robots_txt=True,
            min_request_delay_ms=100,
        )

    def get_environment_config(self) -> AutoScrapResilienceConfig:
        """Layer 2: Environment-aware configuration (dev/staging/prod).

        Returns configuration tuned for current environment.
        """
        if self.environment == Environment.DEVELOPMENT:
            return AutoScrapResilienceConfig(
                max_retries=2,
                timeout_seconds=15.0,  # Faster timeouts in dev
                initial_backoff_seconds=0.5,
                max_backoff_seconds=3.0,
                backoff_multiplier=2.0,
                circuit_breaker_threshold=3,
                circuit_breaker_timeout_seconds=30,
                circuit_breaker_recovery_ratio=0.5,
                fallback_mode="fail_fast",  # Fail fast in development
                enable_observability=True,
                request_batch_size=5,  # Smaller batches
                max_concurrent_workers=2,  # Fewer parallel requests
                respect_robots_txt=False,  # More flexible in dev
                min_request_delay_ms=0,
            )

        elif self.environment == Environment.STAGING:
            return AutoScrapResilienceConfig(
                max_retries=3,
                timeout_seconds=25.0,
                initial_backoff_seconds=1.0,
                max_backoff_seconds=8.0,
                backoff_multiplier=1.8,
                circuit_breaker_threshold=5,
                circuit_breaker_timeout_seconds=60,
                circuit_breaker_recovery_ratio=0.5,
                fallback_mode="graceful_degradation",
                enable_observability=True,
                request_batch_size=10,
                max_concurrent_workers=4,
                respect_robots_txt=True,
                min_request_delay_ms=50,
            )

        else:  # PRODUCTION
            return AutoScrapResilienceConfig(
                max_retries=4,
                timeout_seconds=45.0,  # Conservative timeout for production
                initial_backoff_seconds=2.0,
                max_backoff_seconds=15.0,
                backoff_multiplier=1.5,  # More conservative backoff
                circuit_breaker_threshold=8,
                circuit_breaker_timeout_seconds=120,
                circuit_breaker_recovery_ratio=0.5,
                fallback_mode="graceful_degradation",
                enable_observability=True,
                request_batch_size=20,  # Larger batches in prod
                max_concurrent_workers=8,  # More parallel requests
                respect_robots_txt=True,
                min_request_delay_ms=200,  # Respectful delays
            )

    def get_plugin_specific_config(
        self, overrides: Optional[Dict[str, Any]] = None
    ) -> AutoScrapResilienceConfig:
        """Layer 1: Plugin-specific configuration with overrides.

        Merges environment config with plugin-specific overrides.

        Args:
            overrides: Dict of configuration overrides

        Returns:
            Merged configuration
        """
        config = self.get_environment_config()

        if overrides:
            # Apply overrides
            for key, value in overrides.items():
                if hasattr(config, key):
                    setattr(config, key, value)
                    logger.debug(f"Applied override: {key}={value}")
                else:
                    logger.warning(f"Unknown config parameter: {key}")

        return config


def create_autoscrap_resilience_config(
    env: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None
) -> AutoScrapResilienceConfig:
    """Factory function to create AutoScrap resilience configuration.

    Args:
        env: Environment name (development, staging, production) or None to auto-detect
        overrides: Configuration overrides

    Returns:
        AutoScrapResilienceConfig configured for the environment
    """
    if env:
        os.environ["ENVIRONMENT"] = env

    config_mgr = AutoScrapResilienceConfiguration()
    return config_mgr.get_plugin_specific_config(overrides)


__all__ = [
    "AutoScrapResilienceConfiguration",
    "AutoScrapResilienceConfig",
    "create_autoscrap_resilience_config",
]
