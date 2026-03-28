from dataclasses import dataclass
from typing import Dict


@dataclass
class TimeoutConfig:
    page_goto: int = 30
    find_element: int = 10
    wait_for: int = 20
    launch_browser: int = 15


@dataclass
class RetryConfig:
    max_retries: int = 3
    backoff_multiplier: float = 2.0
    initial_delay: int = 1


class PlaywrightResilienceConfig:
    def __init__(self):
        self.timeouts = TimeoutConfig(
            page_goto=30,
            find_element=10,
            wait_for=20,
            launch_browser=15,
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
            "page_goto": self.timeouts.page_goto,
            "find_element": self.timeouts.find_element,
            "wait_for": self.timeouts.wait_for,
            "launch_browser": self.timeouts.launch_browser,
        }
        return timeout_map.get(operation, 30)

    def to_dict(self) -> Dict:
        return {
            "timeouts": {
                "page_goto": self.timeouts.page_goto,
                "find_element": self.timeouts.find_element,
                "wait_for": self.timeouts.wait_for,
                "launch_browser": self.timeouts.launch_browser,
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
