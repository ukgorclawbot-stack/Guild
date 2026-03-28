from typing import Any, Dict, List, Optional


class RustdeskFallbackStrategies:
    @staticmethod
    def empty_device_list() -> Dict[str, Any]:
        return {
            "devices": [],
            "status": "device_list_unavailable",
        }

    @staticmethod
    def connection_unavailable() -> Dict[str, Any]:
        return {
            "connected": False,
            "status": "connection_unavailable",
        }

    @staticmethod
    def cached_device_list() -> Dict[str, Any]:
        return {
            "devices": [],
            "status": "cached_device_list_returned",
            "is_cached": True,
        }

    @staticmethod
    def get_fallback(operation: str) -> Any:
        fallbacks = {
            "device_list": RustdeskFallbackStrategies.empty_device_list,
            "connection": RustdeskFallbackStrategies.connection_unavailable,
            "cached_devices": RustdeskFallbackStrategies.cached_device_list,
        }
        fallback_fn = fallbacks.get(
            operation, RustdeskFallbackStrategies.empty_device_list
        )
        return fallback_fn()
