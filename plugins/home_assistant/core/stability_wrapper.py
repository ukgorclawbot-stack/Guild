"""Stability framework wrapper integration for Home Assistant plugin."""

from typing import Optional, Dict, Any, Callable
from functools import wraps
from loguru import logger

from core.stability_framework import (
    create_stable_plugin_wrapper,
    ObservabilityCollector,
)
from plugins.home_assistant.core.error_classifier import HomeAssistantErrorClassifier
from plugins.home_assistant.core.fallback_strategies import (
    HomeAssistantFallbackRegistry,
)
from plugins.home_assistant.core.resilience_config import (
    create_ha_resilience_config,
)


class HomeAssistantStabilityWrapper:
    """Wraps Home Assistant plugin components with stability framework."""

    def __init__(self, cache=None, config_overrides: Optional[Dict[str, Any]] = None):
        """Initialize wrapper.

        Args:
            cache: Optional cache instance for fallback
            config_overrides: Optional configuration overrides
        """
        self.cache = cache
        self.config_overrides = config_overrides or {}
        self.error_classifier = HomeAssistantErrorClassifier()
        self.observability = ObservabilityCollector()
        self.wrapped_methods = {}

        logger.info("HomeAssistantStabilityWrapper initialized")

    def wrap_connector(self, connector) -> Any:
        """Wrap HomeAssistantConnector with stability framework.

        Args:
            connector: HomeAssistantConnector instance

        Returns:
            Wrapped connector with resilience enabled
        """
        logger.info("Wrapping HomeAssistantConnector with stability framework")

        resilience_config = create_ha_resilience_config(
            config_overrides=self.config_overrides,
        )

        # Wrap get_state
        connector.get_state = self._wrap_method(
            original_method=connector.get_state,
            method_name="HomeAssistantConnector.get_state",
            resilience_config=resilience_config,
            fallback_function=self._create_get_state_fallback(),
        )

        # Wrap call_service
        connector.call_service = self._wrap_method(
            original_method=connector.call_service,
            method_name="HomeAssistantConnector.call_service",
            resilience_config=resilience_config,
            fallback_function=self._create_call_service_fallback(),
        )

        logger.debug("HomeAssistantConnector wrapped successfully")
        return connector

    def wrap_client(self, client) -> Any:
        """Wrap HomeMerlinClient with stability framework.

        Args:
            client: HomeMerlinClient instance

        Returns:
            Wrapped client with resilience enabled
        """
        logger.info("Wrapping HomeMerlinClient with stability framework")

        resilience_config = create_ha_resilience_config(
            config_overrides=self.config_overrides,
        )

        # Wrap get_state
        client.get_state = self._wrap_method(
            original_method=client.get_state,
            method_name="HomeMerlinClient.get_state",
            resilience_config=resilience_config,
            fallback_function=self._create_get_state_fallback(),
        )

        # Wrap call_service
        client.call_service = self._wrap_method(
            original_method=client.call_service,
            method_name="HomeMerlinClient.call_service",
            resilience_config=resilience_config,
            fallback_function=self._create_call_service_fallback(),
        )

        # Wrap check_health
        client.check_health = self._wrap_method(
            original_method=client.check_health,
            method_name="HomeMerlinClient.check_health",
            resilience_config=resilience_config,
            fallback_function=self._create_health_check_fallback(),
        )

        logger.debug("HomeMerlinClient wrapped successfully")
        return client

    # ============================================================================
    # PRIVATE: Wrapper Implementation
    # ============================================================================

    def _wrap_method(
        self,
        original_method: Callable,
        method_name: str,
        resilience_config,
        fallback_function: Optional[Callable] = None,
    ) -> Callable:
        """Wrap a method with resilience framework."""

        @wraps(original_method)
        def sync_wrapper(*args, **kwargs):
            context = {
                "operation": method_name,
                "args_count": len(args),
                "kwargs_keys": list(kwargs.keys()),
            }

            try:
                result = create_stable_plugin_wrapper(
                    func=original_method,
                    error_classifier=self.error_classifier,
                    resilience_config=resilience_config,
                    fallback_func=fallback_function,
                    context=context,
                    observability_collector=self.observability,
                )(*args, **kwargs)

                return result

            except Exception as e:
                logger.error(
                    f"Method {method_name} failed after resilience attempts: {e}"
                )
                raise

        return sync_wrapper

    # ============================================================================
    # FALLBACK FACTORIES
    # ============================================================================

    def _create_get_state_fallback(self) -> Callable:
        """Create fallback for get_state() method."""

        def fallback(entity_id, **kwargs):
            from plugins.home_assistant.core.fallback_strategies import (
                HomeAssistantFallbacks,
            )

            return HomeAssistantFallbacks.fallback_get_state(
                entity_id=entity_id,
                cache=self.cache,
                **kwargs,
            )

        return fallback

    def _create_call_service_fallback(self) -> Callable:
        """Create fallback for call_service() method."""

        def fallback(domain, service, service_data=None, **kwargs):
            from plugins.home_assistant.core.fallback_strategies import (
                HomeAssistantFallbacks,
            )

            return HomeAssistantFallbacks.fallback_call_service(
                domain=domain,
                service=service,
                service_data=service_data,
                cache=self.cache,
                **kwargs,
            )

        return fallback

    def _create_health_check_fallback(self) -> Callable:
        """Create fallback for health_check() method."""

        def fallback(**kwargs):
            logger.warning("HomeMerlinClient.check_health() fallback")
            return False

        return fallback

    def get_metrics(self) -> Dict[str, Any]:
        """Get observability metrics collected during operation."""
        return self.observability.export_for_lane_d()


def wrap_home_assistant_plugin(
    connector=None,
    client=None,
    cache=None,
    config_overrides: Optional[Dict[str, Any]] = None,
) -> tuple:
    """Factory function to wrap all Home Assistant plugin components.

    Args:
        connector: Optional HomeAssistantConnector instance
        client: Optional HomeMerlinClient instance
        cache: Optional cache instance
        config_overrides: Optional configuration overrides

    Returns:
        Tuple of (wrapped_connector, wrapped_client, wrapper_instance)
    """
    logger.info("Wrapping Home Assistant plugin with stability framework")

    wrapper = HomeAssistantStabilityWrapper(
        cache=cache, config_overrides=config_overrides
    )

    wrapped_connector = wrapper.wrap_connector(connector) if connector else None
    wrapped_client = wrapper.wrap_client(client) if client else None

    logger.info("Home Assistant plugin wrapping complete")

    return wrapped_connector, wrapped_client, wrapper


__all__ = ["HomeAssistantStabilityWrapper", "wrap_home_assistant_plugin"]
