"""
DurableSubjectManager - NATS JetStream Stream Lifecycle Management

Handles creation, deletion, and monitoring of JetStream streams for the Hive
Reliability Runtime. Manages replication, retention policies, and stream health.

Phase 3.2 Component: Distributed Durability Layer
Builds on Phase 3.0 DurableOutbox (local persistence)
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any
import asyncio
from abc import ABC, abstractmethod


# ============================================================================
# Data Models
# ============================================================================

class RetentionPolicyType(str, Enum):
    """Types of retention policies for streams."""
    LIMITS = "limits"  # Size/count-based
    TIME = "time"  # Time-based
    INTEREST = "interest"  # Keep while consumers exist
    WORK_QUEUE = "workqueue"  # For consumer acks


@dataclass
class RetentionPolicy:
    """Retention policy configuration for a stream."""

    policy_type: RetentionPolicyType = RetentionPolicyType.LIMITS
    
    # Time-based: Keep messages for N hours
    max_age_hours: Optional[int] = 168  # 7 days default
    
    # Size-based: Keep last N megabytes
    max_bytes: Optional[int] = None
    
    # Count-based: Keep last N messages
    max_messages: Optional[int] = None
    
    # For WORK_QUEUE: Discard completed messages
    discard_policy: str = "old"  # "old" or "new"
    
    def __post_init__(self):
        """Validate retention policy."""
        if self.policy_type == RetentionPolicyType.TIME and self.max_age_hours is None:
            raise ValueError("TIME retention policy requires max_age_hours")
        
        if self.policy_type == RetentionPolicyType.LIMITS:
            if self.max_bytes is None and self.max_messages is None and self.max_age_hours is None:
                raise ValueError("LIMITS retention policy requires at least one limit")


@dataclass
class StreamStatus:
    """Current status of a JetStream stream."""
    
    subject: str
    state: str  # "healthy", "degraded", "failed"
    message_count: int
    byte_count: int
    first_sequence: int
    last_sequence: int
    consumer_count: int
    replicas: List[str] = field(default_factory=list)  # Node IDs
    replication_factor: int = 3
    healthy: bool = True
    error_message: Optional[str] = None
    last_updated_utc: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    retention_policy: Optional[RetentionPolicy] = None
    
    def is_healthy(self) -> bool:
        """Check if stream is in healthy state."""
        return self.state == "healthy" and self.healthy
    
    def replica_status(self) -> Dict[str, bool]:
        """Get health status of each replica."""
        return {replica: True for replica in self.replicas}  # Simplified


# ============================================================================
# Stream Abstractions
# ============================================================================

class StreamConnection(ABC):
    """Abstract base for JetStream connection."""
    
    @abstractmethod
    async def is_connected(self) -> bool:
        """Check if connected to JetStream."""
        pass
    
    @abstractmethod
    async def ping(self) -> bool:
        """Ping the JetStream server."""
        pass


class MockStreamConnection(StreamConnection):
    """Mock JetStream connection for testing."""
    
    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail
        self._connected = not should_fail
        self._streams: Dict[str, Any] = {}
    
    async def is_connected(self) -> bool:
        return self._connected
    
    async def ping(self) -> bool:
        return not self.should_fail


# ============================================================================
# Main Component
# ============================================================================

class DurableSubjectManager:
    """
    Manages NATS JetStream streams for durable subject-based messaging.
    
    Responsibilities:
    - Create/delete streams for each subject (topic)
    - Configure replication factor and retention policies
    - Monitor stream health and replica status
    - Reconfigure streams (add/remove replicas)
    - Track per-stream metadata
    
    Storage: In-memory cache + JetStream server
    Concurrency: Async-safe with locks
    """
    
    def __init__(
        self,
        connection: Optional[StreamConnection] = None,
        default_replication_factor: int = 3,
        default_retention: Optional[RetentionPolicy] = None,
        logger: Optional[logging.Logger] = None,
    ):
        """
        Initialize DurableSubjectManager.
        
        Args:
            connection: JetStream connection (uses mock if None)
            default_replication_factor: Default replication count (1-5)
            default_retention: Default retention policy
            logger: Logger instance
        """
        self.connection = connection or MockStreamConnection()
        self.default_replication_factor = max(1, min(5, default_replication_factor))
        self.default_retention = default_retention or RetentionPolicy()
        self.logger = logger or logging.getLogger(__name__)
        
        # Stream metadata cache: subject -> StreamStatus
        self._streams: Dict[str, StreamStatus] = {}
        self._lock = asyncio.Lock()
        
        # Track creation/deletion history
        self._creation_history: List[Dict[str, Any]] = []
        self._deletion_history: List[Dict[str, Any]] = []
    
    async def create_stream(
        self,
        subject: str,
        replication_factor: Optional[int] = None,
        retention_policy: Optional[RetentionPolicy] = None,
        description: Optional[str] = None,
    ) -> StreamStatus:
        """
        Create a new stream for the given subject.
        
        Args:
            subject: NATS subject (e.g., "operations.guild.scheduler")
            replication_factor: Number of replicas (1-5, default 3)
            retention_policy: Retention configuration
            description: Human-readable description
        
        Returns:
            StreamStatus with initial metadata
        
        Raises:
            ValueError: If subject invalid or already exists
            ConnectionError: If cannot reach JetStream
        """
        if not subject or not isinstance(subject, str):
            raise ValueError(f"Invalid subject: {subject}")
        
        if subject in self._streams:
            raise ValueError(f"Stream for subject '{subject}' already exists")
        
        async with self._lock:
            # Validate connection
            if not await self.connection.is_connected():
                raise ConnectionError("Not connected to JetStream")
            
            # Use defaults if not specified
            replication = replication_factor or self.default_replication_factor
            replication = max(1, min(5, replication))
            
            retention = retention_policy or self.default_retention
            
            # Create initial status
            status = StreamStatus(
                subject=subject,
                state="healthy",
                message_count=0,
                byte_count=0,
                first_sequence=1,
                last_sequence=0,
                consumer_count=0,
                replicas=[f"node-{i}" for i in range(replication)],
                replication_factor=replication,
                retention_policy=retention,
            )
            
            # Store in cache
            self._streams[subject] = status
            
            # Record creation
            self._creation_history.append({
                "subject": subject,
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "replication_factor": replication,
            })
            
            self.logger.info(
                f"Created stream for subject '{subject}' "
                f"with replication factor {replication}"
            )
            
            return status
    
    async def delete_stream(self, subject: str) -> None:
        """
        Delete a stream.
        
        Args:
            subject: Subject whose stream should be deleted
        
        Raises:
            ValueError: If stream doesn't exist
            ConnectionError: If cannot reach JetStream
        """
        if subject not in self._streams:
            raise ValueError(f"Stream for subject '{subject}' does not exist")
        
        async with self._lock:
            if not await self.connection.is_connected():
                raise ConnectionError("Not connected to JetStream")
            
            # Remove from cache
            status = self._streams.pop(subject)
            
            # Record deletion
            self._deletion_history.append({
                "subject": subject,
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "message_count": status.message_count,
            })
            
            self.logger.info(f"Deleted stream for subject '{subject}'")
    
    async def get_stream(self, subject: str) -> StreamStatus:
        """
        Get current stream status.
        
        Args:
            subject: Subject to query
        
        Returns:
            StreamStatus with current metadata
        
        Raises:
            ValueError: If stream doesn't exist
        """
        if subject not in self._streams:
            raise ValueError(f"Stream for subject '{subject}' does not exist")
        
        async with self._lock:
            return self._streams[subject]
    
    async def get_stream_status(self, subject: str) -> StreamStatus:
        """
        Alias for get_stream() - get current stream status.
        
        Args:
            subject: Subject to query
        
        Returns:
            StreamStatus
        
        Raises:
            ValueError: If stream doesn't exist
        """
        return await self.get_stream(subject)
    
    async def list_streams(self) -> List[StreamStatus]:
        """
        List all active streams.
        
        Returns:
            List of StreamStatus for all subjects
        """
        async with self._lock:
            return list(self._streams.values())
    
    async def stream_exists(self, subject: str) -> bool:
        """
        Check if stream exists for subject.
        
        Args:
            subject: Subject to check
        
        Returns:
            True if stream exists, False otherwise
        """
        async with self._lock:
            return subject in self._streams
    
    async def reconfigure_replication(
        self,
        subject: str,
        replication_factor: int,
    ) -> StreamStatus:
        """
        Reconfigure the replication factor for a stream.
        
        Args:
            subject: Subject whose stream should be reconfigured
            replication_factor: New replication factor (1-5)
        
        Returns:
            Updated StreamStatus
        
        Raises:
            ValueError: If stream doesn't exist or factor invalid
            ConnectionError: If cannot reach JetStream
        """
        if subject not in self._streams:
            raise ValueError(f"Stream for subject '{subject}' does not exist")
        
        replication_factor = max(1, min(5, replication_factor))
        
        async with self._lock:
            if not await self.connection.is_connected():
                raise ConnectionError("Not connected to JetStream")
            
            status = self._streams[subject]
            
            # Update replicas
            status.replicas = [f"node-{i}" for i in range(replication_factor)]
            status.replication_factor = replication_factor
            status.last_updated_utc = datetime.utcnow().isoformat() + "Z"
            
            self.logger.info(
                f"Reconfigured stream '{subject}' "
                f"replication factor to {replication_factor}"
            )
            
            return status
    
    async def update_retention(
        self,
        subject: str,
        retention_policy: RetentionPolicy,
    ) -> StreamStatus:
        """
        Update retention policy for a stream.
        
        Args:
            subject: Subject whose stream should be updated
            retention_policy: New retention policy
        
        Returns:
            Updated StreamStatus
        
        Raises:
            ValueError: If stream doesn't exist
        """
        if subject not in self._streams:
            raise ValueError(f"Stream for subject '{subject}' does not exist")
        
        async with self._lock:
            status = self._streams[subject]
            status.retention_policy = retention_policy
            status.last_updated_utc = datetime.utcnow().isoformat() + "Z"
            
            self.logger.info(
                f"Updated retention policy for stream '{subject}' "
                f"to {retention_policy.policy_type.value}"
            )
            
            return status
    
    async def get_health_status(self) -> Dict[str, Any]:
        """
        Get overall health status of all streams.
        
        Returns:
            Health status summary
        """
        async with self._lock:
            healthy = sum(1 for s in self._streams.values() if s.is_healthy())
            total = len(self._streams)
            
            return {
                "total_streams": total,
                "healthy_streams": healthy,
                "degraded_streams": total - healthy,
                "connected": await self.connection.is_connected(),
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
    
    async def cleanup(self) -> None:
        """
        Cleanup resources (close connections, etc).
        
        Note: This is a no-op for the mock implementation.
        Real implementation would close JetStream connection.
        """
        async with self._lock:
            self.logger.info("Cleaning up DurableSubjectManager")


# ============================================================================
# Factory Functions
# ============================================================================

async def create_durable_subject_manager(
    connection: Optional[StreamConnection] = None,
    default_replication_factor: int = 3,
) -> DurableSubjectManager:
    """
    Factory function to create and initialize DurableSubjectManager.
    
    Args:
        connection: JetStream connection
        default_replication_factor: Default replication count
    
    Returns:
        Initialized DurableSubjectManager
    """
    manager = DurableSubjectManager(
        connection=connection,
        default_replication_factor=default_replication_factor,
    )
    
    # Verify connection
    if not await manager.connection.is_connected():
        raise ConnectionError("Cannot connect to JetStream")
    
    return manager
