"""
Chaos Engine - Phase 5A

Provides failure injection and simulated stress for the AaroneousAutomationSuite
stability framework. This allows validating that error classifiers, retries,
and fallbacks are working as intended under adverse conditions.
"""

import random
import time
import logging
from typing import Any, Callable, Dict, List, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class FailureMode(Enum):
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    API_ERROR = "api_error"
    AUTH_FAILURE = "auth_failure"
    RANDOM_JITTER = "jitter"
    NONE = "none"


class ChaosEngine:
    """
    Simulates various failure modes for plugin operations.

    Can be used to wrap any function and inject faults based on
    configured probability or specific failure modes.
    """

    def __init__(self):
        self.active_failures: Dict[str, Dict[str, Any]] = {}
        self.total_injections = 0

    def configure_fault(
        self,
        plugin_name: str,
        probability: float = 0.0,
        mode: FailureMode = FailureMode.NONE,
        delay_range: tuple = (0.1, 2.0),
    ):
        """Configure fault injection parameters for a plugin"""
        self.active_failures[plugin_name] = {
            "probability": max(0.0, min(1.0, probability)),
            "mode": mode,
            "delay_range": delay_range,
        }
        logger.info(f"Chaos configured for {plugin_name}: {mode} (p={probability})")

    def clear_faults(self, plugin_name: Optional[str] = None):
        """Clear all or specific plugin faults"""
        if plugin_name:
            self.active_failures.pop(plugin_name, None)
        else:
            self.active_failures.clear()
        logger.info("Chaos faults cleared.")

    def inject(self, plugin_name: str, func: Callable, *args, **kwargs) -> Any:
        """
        Wrap a function call and potentially inject a failure.
        """
        config = self.active_failures.get(plugin_name)

        # No config or lucky roll -> execute normally
        if not config or random.random() > config["probability"]:
            return func(*args, **kwargs)

        self.total_injections += 1
        mode = config["mode"]

        logger.warning(f"CHAOS: Injecting {mode.value} into {plugin_name} operation")

        if mode == FailureMode.TIMEOUT:
            # Simulate a timeout by sleeping longer than the standard 30s timeout
            delay = config["delay_range"][1] + 5.0
            time.sleep(delay)
            raise TimeoutError(f"Simulated timeout in {plugin_name}")

        elif mode == FailureMode.NETWORK_ERROR:
            raise ConnectionError(f"Simulated network failure for {plugin_name}")

        elif mode == FailureMode.API_ERROR:
            raise ValueError(f"Simulated API 500 internal error from {plugin_name}")

        elif mode == FailureMode.AUTH_FAILURE:
            raise PermissionError(f"Simulated authentication expired for {plugin_name}")

        elif mode == FailureMode.RANDOM_JITTER:
            delay = random.uniform(*config["delay_range"])
            time.sleep(delay)
            return func(*args, **kwargs)

        return func(*args, **kwargs)


# Global chaos instance
_chaos_engine = ChaosEngine()


def get_chaos_engine() -> ChaosEngine:
    return _chaos_engine
