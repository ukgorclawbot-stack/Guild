from typing import Any, Dict, List, Optional


class FlowLauncherFallbackStrategies:
    @staticmethod
    def empty_command_result() -> Dict[str, Any]:
        return {
            "result": None,
            "output": "",
            "status": "command_result_unavailable",
        }

    @staticmethod
    def launch_disabled() -> Dict[str, Any]:
        return {
            "launched": False,
            "status": "launch_disabled",
        }

    @staticmethod
    def empty_search_results() -> Dict[str, Any]:
        return {
            "results": [],
            "status": "search_results_unavailable",
        }

    @staticmethod
    def get_fallback(operation: str) -> Any:
        fallbacks = {
            "command_result": FlowLauncherFallbackStrategies.empty_command_result,
            "launch": FlowLauncherFallbackStrategies.launch_disabled,
            "search": FlowLauncherFallbackStrategies.empty_search_results,
        }
        fallback_fn = fallbacks.get(
            operation, FlowLauncherFallbackStrategies.empty_command_result
        )
        return fallback_fn()
