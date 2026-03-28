from typing import Any, Dict, List, Optional


class AirflowFallbackStrategies:
    @staticmethod
    def empty_dag_list() -> Dict[str, Any]:
        return {
            "dags": [],
            "status": "dag_list_unavailable",
        }

    @staticmethod
    def health_check_unavailable() -> Dict[str, Any]:
        return {
            "healthy": False,
            "status": "health_check_unavailable",
        }

    @staticmethod
    def disabled_dag_trigger() -> Dict[str, Any]:
        return {
            "dag_run_id": None,
            "triggered": False,
            "status": "dag_trigger_disabled",
        }

    @staticmethod
    def get_fallback(operation: str) -> Any:
        fallbacks = {
            "dag_list": AirflowFallbackStrategies.empty_dag_list,
            "health_check": AirflowFallbackStrategies.health_check_unavailable,
            "dag_trigger": AirflowFallbackStrategies.disabled_dag_trigger,
        }
        fallback_fn = fallbacks.get(operation, AirflowFallbackStrategies.empty_dag_list)
        return fallback_fn()
