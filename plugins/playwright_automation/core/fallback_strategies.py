from typing import Any, Dict, Optional


class PlaywrightFallbackStrategies:
    @staticmethod
    def safe_browser_context() -> Dict[str, Any]:
        return {
            "browser": None,
            "context": None,
            "page": None,
            "status": "fallback_context_created",
        }

    @staticmethod
    def empty_page_result() -> Dict[str, Any]:
        return {
            "content": "",
            "title": "",
            "url": "",
            "status": "page_result_unavailable",
        }

    @staticmethod
    def cancelled_navigation() -> Dict[str, Any]:
        return {
            "navigated": False,
            "url": None,
            "status": "navigation_cancelled",
        }

    @staticmethod
    def get_fallback(operation: str) -> Any:
        fallbacks = {
            "browser_context": PlaywrightFallbackStrategies.safe_browser_context,
            "page_result": PlaywrightFallbackStrategies.empty_page_result,
            "navigation": PlaywrightFallbackStrategies.cancelled_navigation,
        }
        fallback_fn = fallbacks.get(
            operation, PlaywrightFallbackStrategies.safe_browser_context
        )
        return fallback_fn()
