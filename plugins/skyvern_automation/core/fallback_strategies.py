from typing import Any, Dict, List, Optional


class SkyvernFallbackStrategies:
    @staticmethod
    def empty_workflow_list() -> Dict[str, Any]:
        return {
            "workflows": [],
            "status": "workflow_list_unavailable",
        }

    @staticmethod
    def image_analysis_failed() -> Dict[str, Any]:
        return {
            "analysis": None,
            "status": "image_analysis_failed",
            "fallback": True,
        }

    @staticmethod
    def cached_workflow_result() -> Dict[str, Any]:
        return {
            "workflow_id": None,
            "result": None,
            "status": "cached_result_returned",
            "is_cached": True,
        }

    @staticmethod
    def get_fallback(operation: str) -> Any:
        fallbacks = {
            "workflow_list": SkyvernFallbackStrategies.empty_workflow_list,
            "image_analysis": SkyvernFallbackStrategies.image_analysis_failed,
            "workflow_result": SkyvernFallbackStrategies.cached_workflow_result,
        }
        fallback_fn = fallbacks.get(
            operation, SkyvernFallbackStrategies.empty_workflow_list
        )
        return fallback_fn()
