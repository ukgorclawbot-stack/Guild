"""
Hive-specific exceptions for distributed memory substrate.
"""


class HiveError(Exception):
    """Base exception for all hive-related errors."""

    pass


class MemoryNodeError(HiveError):
    """Raised when a memory node operation fails."""

    pass


class ConsistencyError(HiveError):
    """Raised when a consistency violation is detected."""

    pass


class ClusterError(HiveError):
    """Raised when a cluster coordination error occurs."""

    pass


class DurabilityError(HiveError):
    """Raised when durability operation fails."""

    pass


class StateNotFound(MemoryNodeError):
    """Raised when requested state is not found."""

    pass


class OperationTimeout(MemoryNodeError):
    """Raised when an operation times out."""

    pass
