from dataclasses import dataclass
from typing import Dict


@dataclass
class TimeoutConfig:
    connect: int = 20
    api_call: int = 10
    device_control: int = 30


@dataclass
class RetryConfig:
    max_retries: int = 3
    backoff_multiplier: float = 2.0
    initial_delay: int = 1


class RustdeskResilienceConfig:
    def __init__(self):
        self.timeouts = TimeoutConfig(
            connect=20,
            api_call=10,
            device_control=30,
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
            "connect": self.timeouts.connect,
            "api_call": self.timeouts.api_call,
            "device_control": self.timeouts.device_control,
        }
        return timeout_map.get(operation, 20)

    def to_dict(self) -> Dict:
        return {
            "timeouts": {
                "connect": self.timeouts.connect,
                "api_call": self.timeouts.api_call,
                "device_control": self.timeouts.device_control,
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
