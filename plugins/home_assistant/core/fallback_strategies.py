"""Fallback strategies for Home Assistant operations.

Provides graceful degradation when:
- Home Assistant server is unavailable
- Network connectivity is lost
- Rate limits are exceeded
- API responses are malformed
"""

from typing import Optional, Dict, Any
from loguru import logger
from datetime import datetime


class HomeAssistantFallbacks:
    """Fallback functions for Home Assistant operations."""

    @staticmethod
    def fallback_get_state(
        entity_id: str, cache=None, **kwargs
    ) -> Optional[Dict[str, Any]]:
        """Fallback for get_state operation.

        When Home Assistant is unavailable:
        1. Return cached state (if available and recent)
        2. Return None or minimal state dict

        Args:
            entity_id: Entity to get state for
            cache: Optional cache instance
            **kwargs: Additional parameters

        Returns:
            State dict or None
        """
        logger.warning(f"Using fallback for get_state({entity_id})")

        # Try cache
        if cache:
            try:
                cached_state = cache.get(entity_id)
                if cached_state:
                    logger.info(f"Returning cached state for {entity_id}")
                    return cached_state
            except Exception as e:
                logger.debug(f"Cache retrieval failed: {e}")

        # Return None (caller should handle gracefully)
        logger.warning(f"No cached state available for {entity_id}")
        return None

    @staticmethod
    def fallback_call_service(
        domain: str,
        service: str,
        service_data: Optional[Dict[str, Any]] = None,
        cache=None,
        **kwargs,
    ) -> bool:
        """Fallback for call_service operation.

        When Home Assistant is unavailable:
        1. Queue the command for retry (if queueing available)
        2. Return False to indicate failure

        Args:
            domain: Service domain (e.g., 'light')
            service: Service name (e.g., 'turn_on')
            service_data: Service parameters
            cache: Optional cache/queue instance
            **kwargs: Additional parameters

        Returns:
            False (service call failed)
        """
        logger.warning(f"Using fallback for call_service({domain}.{service})")

        service_data = service_data or {}

        # Try to queue for later execution
        if cache and hasattr(cache, "queue_operation"):
            try:
                logger.debug(f"Attempting to queue {domain}.{service}")
                cache.queue_operation(
                    operation="call_service",
                    domain=domain,
                    service=service,
                    service_data=service_data,
                    timestamp=datetime.now().isoformat(),
                )
                logger.info(f"Queued {domain}.{service} for later execution")
                return True  # Queued successfully
            except Exception as e:
                logger.debug(f"Failed to queue operation: {e}")

        # Unable to execute or queue
        logger.warning(f"Could not execute or queue {domain}.{service}")
        return False

    @staticmethod
    def fallback_check_health(**kwargs) -> bool:
        """Fallback for health_check operation.

        When health check fails, return False.

        Returns:
            False (service unhealthy)
        """
        logger.warning("Using fallback for check_health()")
        return False

    @staticmethod
    def fallback_list_entities(**kwargs) -> list:
        """Fallback for list_entities operation.

        When Home Assistant is unavailable, return empty list.

        Returns:
            Empty list
        """
        logger.warning("Using fallback for list_entities()")
        return []


class HomeAssistantFallbackRegistry:
    """Registry mapping plugin methods to their fallback functions."""

    FALLBACK_MAP = {
        "HomeAssistantConnector.get_state": HomeAssistantFallbacks.fallback_get_state,
        "HomeAssistantConnector.call_service": HomeAssistantFallbacks.fallback_call_service,
        "HomeAssistantConnector.check_health": HomeAssistantFallbacks.fallback_check_health,
        "HomeMerlinClient.get_state": HomeAssistantFallbacks.fallback_get_state,
        "HomeMerlinClient.call_service": HomeAssistantFallbacks.fallback_call_service,
        "HomeMerlinClient.check_health": HomeAssistantFallbacks.fallback_check_health,
    }

    @classmethod
    def get_fallback(cls, method_key: str) -> Optional[callable]:
        """Get fallback function for a method.

        Args:
            method_key: Method identifier (e.g., "HomeAssistantConnector.get_state")

        Returns:
            Fallback function or None
        """
        return cls.FALLBACK_MAP.get(method_key)

    @classmethod
    def has_fallback(cls, method_key: str) -> bool:
        """Check if fallback exists for method.

        Args:
            method_key: Method identifier

        Returns:
            True if fallback exists
        """
        return method_key in cls.FALLBACK_MAP


__all__ = ["HomeAssistantFallbacks", "HomeAssistantFallbackRegistry"]
