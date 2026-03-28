from dataclasses import dataclass
from typing import Dict


@dataclass
class TimeoutConfig:
    search: int = 10
    execute: int = 20
    index: int = 30


@dataclass
class RetryConfig:
    max_retries: int = 3
    backoff_multiplier: float = 2.0
    initial_delay: int = 1


class FlowLauncherResilienceConfig:
    def __init__(self):
        self.timeouts = TimeoutConfig(
            search=10,
            execute=20,
            index=30,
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
            "search": self.timeouts.search,
            "execute": self.timeouts.execute,
            "index": self.timeouts.index,
        }
        return timeout_map.get(operation, 20)

    def to_dict(self) -> Dict:
        return {
            "timeouts": {
                "search": self.timeouts.search,
                "execute": self.timeouts.execute,
                "index": self.timeouts.index,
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
