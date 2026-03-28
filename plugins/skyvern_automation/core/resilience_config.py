from dataclasses import dataclass
from typing import Dict


@dataclass
class TimeoutConfig:
    analyze_image: int = 30
    workflow_execution: int = 60
    api_call: int = 10


@dataclass
class RetryConfig:
    max_retries: int = 3
    backoff_multiplier: float = 2.0
    initial_delay: int = 1


class SkyvernResilienceConfig:
    def __init__(self):
        self.timeouts = TimeoutConfig(
            analyze_image=30,
            workflow_execution=60,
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
            "analyze_image": self.timeouts.analyze_image,
            "workflow_execution": self.timeouts.workflow_execution,
            "api_call": self.timeouts.api_call,
        }
        return timeout_map.get(operation, 30)

    def to_dict(self) -> Dict:
        return {
            "timeouts": {
                "analyze_image": self.timeouts.analyze_image,
                "workflow_execution": self.timeouts.workflow_execution,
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
