"""
Distributed Autonomy Exceptions
"""


class DistributedError(Exception):
    """Base exception for distributed autonomy errors"""

    pass


class ClusterError(DistributedError):
    """Errors related to cluster operations"""

    pass


class NodeError(ClusterError):
    """Errors related to node operations"""

    pass


class LeaderElectionError(DistributedError):
    """Errors related to leader election"""

    pass


class IncidentDistributionError(DistributedError):
    """Errors related to incident distribution"""

    pass


class DeduplicationError(DistributedError):
    """Errors related to cross-cluster deduplication"""

    pass


class NodeNotFoundError(NodeError):
    """Node not found in cluster"""

    pass


class ClusterNotFormedException(ClusterError):
    """Cluster not properly formed"""

    pass


class HealthCheckFailedError(NodeError):
    """Health check failed for node"""

    pass
