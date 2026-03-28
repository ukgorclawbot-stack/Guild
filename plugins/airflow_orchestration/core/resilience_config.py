from dataclasses import dataclass
from typing import Dict


@dataclass
class TimeoutConfig:
    dag_trigger: int = 30
    health_check: int = 10
    api_call: int = 10


@dataclass
class RetryConfig:
    max_retries: int = 3
    backoff_multiplier: float = 2.0
    initial_delay: int = 1


class AirflowResilienceConfig:
    def __init__(self):
        self.timeouts = TimeoutConfig(
            dag_trigger=30,
            health_check=10,
            api_call=10,
        )
        self.retries = RetryConfig(
            max_retries=3,
            backoff_multiplier=2.0,
            initial_delay=1,
        )
        self.circuit_breaker_enabled = True
        self.circuit_breaker_threshold = 5
        self.circuit_breaker_reset_timeout = 60

    def get_timeout(self, operation: str) -> int:
        timeout_map = {
            "dag_trigger": self.timeouts.dag_trigger,
            "health_check": self.timeouts.health_check,
            "api_call": self.timeouts.api_call,
        }
        return timeout_map.get(operation, 30)

    def to_dict(self) -> Dict:
        return {
            "timeouts": {
                "dag_trigger": self.timeouts.dag_trigger,
                "health_check": self.timeouts.health_check,
                "api_call": self.timeouts.api_call,
            },
            "retries": {
                "max_retries": self.retries.max_retries,
                "backoff_multiplier": self.retries.backoff_multiplier,
                "initial_delay": self.retries.initial_delay,
            },
            "circuit_breaker_enabled": self.circuit_breaker_enabled,
            "circuit_breaker_threshold": self.circuit_breaker_threshold,
            "circuit_breaker_reset_timeout": self.circuit_breaker_reset_timeout,
        }
