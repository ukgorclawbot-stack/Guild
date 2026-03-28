import asyncio
from typing import Any, Callable, Optional, TypeVar
from .error_classifier import PlaywrightErrorClassifier, ClassifiedError
from .fallback_strategies import PlaywrightFallbackStrategies
from .resilience_config import PlaywrightResilienceConfig

T = TypeVar("T")


class PlaywrightStabilityWrapper:
    def __init__(self):
        self.error_classifier = PlaywrightErrorClassifier()
        self.fallback_strategies = PlaywrightFallbackStrategies()
        self.resilience_config = PlaywrightResilienceConfig()
        self.failures = {}

    async def wrap_async_operation(
        self,
        operation: Callable,
        operation_name: str = "async_operation",
        fallback_operation: str = "browser_context",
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
        fallback_operation: str = "browser_context",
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
