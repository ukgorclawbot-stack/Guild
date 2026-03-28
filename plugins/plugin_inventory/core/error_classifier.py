"""Error classifier for plugin_inventory plugin."""

from enum import Enum
from typing import Optional


class ErrorType(Enum):
    """Plugin Inventory error types."""

    INVENTORY_LOAD_FAILURE = "inventory_load_failure"
    PLUGIN_NOT_REGISTERED = "plugin_not_registered"
    DUPLICATE_PLUGIN = "duplicate_plugin"
    INVALID_PLUGIN_METADATA = "invalid_plugin_metadata"
    TIMEOUT = "timeout"
    STORAGE_CORRUPTION = "storage_corruption"
    SYNC_FAILURE = "sync_failure"


class ErrorClassifier:
    """Classifies errors for plugin_inventory."""

    @staticmethod
    def classify(error: Exception) -> Optional[ErrorType]:
        """Classify an error."""
        error_str = str(error).lower()

        if "load" in error_str or "inventory" in error_str:
            return ErrorType.INVENTORY_LOAD_FAILURE
        elif "not registered" in error_str or "not found" in error_str:
            return ErrorType.PLUGIN_NOT_REGISTERED
        elif "duplicate" in error_str or "already exists" in error_str:
            return ErrorType.DUPLICATE_PLUGIN
        elif "metadata" in error_str or "invalid" in error_str:
            return ErrorType.INVALID_PLUGIN_METADATA
        elif "timeout" in error_str or "timed out" in error_str:
            return ErrorType.TIMEOUT
        elif "corrupt" in error_str or "integrity" in error_str:
            return ErrorType.STORAGE_CORRUPTION
        elif "sync" in error_str or "synchron" in error_str:
            return ErrorType.SYNC_FAILURE

        return ErrorType.INVENTORY_LOAD_FAILURE
