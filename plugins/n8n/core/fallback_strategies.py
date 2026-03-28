from typing import Any, Dict, Optional


class N8nFallbackStrategies:
    @staticmethod
    def empty_workflow_execution_result() -> Dict[str, Any]:
        return {
            "execution_id": None,
            "result": None,
            "status": "execution_unavailable",
        }

    @staticmethod
    def disabled_endpoint_status() -> Dict[str, Any]:
        return {
            "endpoint": None,
            "available": False,
            "status": "endpoint_disabled",
        }

    @staticmethod
    def cached_workflow() -> Dict[str, Any]:
        return {
            "workflow_id": None,
            "workflow": None,
            "status": "cached_workflow_returned",
            "is_cached": True,
        }

    @staticmethod
    def get_fallback(operation: str) -> Any:
        fallbacks = {
            "workflow_execution": N8nFallbackStrategies.empty_workflow_execution_result,
            "endpoint_status": N8nFallbackStrategies.disabled_endpoint_status,
            "workflow": N8nFallbackStrategies.cached_workflow,
        }
        fallback_fn = fallbacks.get(
            operation, N8nFallbackStrategies.empty_workflow_execution_result
        )
        return fallback_fn()
