import asyncio
from typing import Any, Callable, Optional, TypeVar
from .error_classifier import FlowLauncherErrorClassifier, ClassifiedError
from .fallback_strategies import FlowLauncherFallbackStrategies
from .resilience_config import FlowLauncherResilienceConfig

T = TypeVar("T")


class FlowLauncherStabilityWrapper:
    def __init__(self):
        self.error_classifier = FlowLauncherErrorClassifier()
        self.fallback_strategies = FlowLauncherFallbackStrategies()
        self.resilience_config = FlowLauncherResilienceConfig()
        self.failures = {}

    async def wrap_async_operation(
        self,
        operation: Callable,
        operation_name: str = "async_operation",
        fallback_operation: str = "command_result",
    ) -> Any:
        try:
            timeout = self.resilience_config.get_timeout(operation_name)
            result = await asyncio.wait_for(operation(), timeout=timeout)
            return result
        except asyncio.TimeoutError as e:
            classified_error = self.error_classifier.classify(e)
            self._track_failure(operation_name, classified_error)
            return self.fallback_strategies.get_fallback(fallback_operation)
        except Exception as e:
            classified_error = self.error_classifier.classify(e)
            self._track_failure(operation_name, classified_error)
            return self.fallback_strategies.get_fallback(fallback_operation)

    def wrap_sync_operation(
        self,
        operation: Callable,
        operation_name: str = "sync_operation",
        fallback_operation: str = "command_result",
    ) -> Any:
        try:
            result = operation()
            return result
        except Exception as e:
            classified_error = self.error_classifier.classify(e)
            self._track_failure(operation_name, classified_error)
            return self.fallback_strategies.get_fallback(fallback_operation)

    def _track_failure(self, operation: str, error: ClassifiedError) -> None:
        if operation not in self.failures:
            self.failures[operation] = []
        self.failures[operation].append(
            {
                "category": error.category.value,
                "severity": error.severity.value,
                "message": error.message,
            }
        )

    def get_failure_summary(self) -> dict:
        return {"failures": self.failures}
