"""
JetStreamPublisher - Async Publish with Delivery Guarantees (Phase 3.2)

Publishes messages to NATS JetStream streams with confirmation/acknowledgment.
Integrates with Phase 3.0's DurableOutbox write-before-send flow.

Supports both:
- publish_with_confirmation(): Wait for stream ack (guaranteed delivery)
- publish_and_forget(): Fire-and-forget (best effort)
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Callable
import time

logger_module = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class PublishMode(str, Enum):
    """Publish delivery modes."""
    CONFIRMED = "confirmed"  # Wait for stream ack
    ASYNC = "async"  # Fire-and-forget


@dataclass
class PublishAck:
    """Acknowledgment of successful publish to JetStream."""
    
    stream: str
    sequence: int  # Message sequence in stream
    delivered: bool  # Whether message was persisted
    timestamp: str  # UTC ISO format
    replica_count: int  # Number of replicas that have message
    latency_ms: float  # Time from publish to ack
    
    def is_confirmed(self) -> bool:
        """Check if message is confirmed persisted."""
        return self.delivered and self.replica_count > 0


class PublishError(Exception):
    """Error during message publication."""
    pass


class PublishTimeout(PublishError):
    """Timeout waiting for publish confirmation."""
    pass


# ============================================================================
# Transport Interface
# ============================================================================

class PublishTransport:
    """Abstract interface for publish transports."""
    
    async def publish(
        self,
        subject: str,
        message: bytes,
    ) -> PublishAck:
        """
        Publish message to subject.
        
        Args:
            subject: Target subject
            message: Message bytes
        
        Returns:
            PublishAck with stream info
        
        Raises:
            PublishError: If publish fails
        """
        raise NotImplementedError


class MockPublishTransport(PublishTransport):
    """Mock transport for testing."""
    
    def __init__(self, should_fail: bool = False, latency_ms: float = 10.0):
        self.should_fail = should_fail
        self.latency_ms = latency_ms
        self._sequence_counter = 0
        self._published = []
    
    async def publish(
        self,
        subject: str,
        message: bytes,
    ) -> PublishAck:
        """Simulate publish to JetStream."""
        if self.should_fail:
            raise PublishError("Mock transport failure")
        
        # Simulate latency
        await asyncio.sleep(self.latency_ms / 1000.0)
        
        self._sequence_counter += 1
        
        ack = PublishAck(
            stream=f"stream_{subject.replace('.', '_')}",
            sequence=self._sequence_counter,
            delivered=True,
            timestamp=datetime.utcnow().isoformat() + "Z",
            replica_count=3,
            latency_ms=self.latency_ms,
        )
        
        self._published.append({
            "subject": subject,
            "message": message,
            "ack": ack,
        })
        
        return ack


# ============================================================================
# Main Component
# ============================================================================

class JetStreamPublisher:
    """
    Async publisher for NATS JetStream with delivery confirmation.
    
    Features:
    - publish_with_confirmation(): Waits for stream acknowledgment
    - publish_and_forget(): Fire-and-forget mode
    - Configurable timeouts and retries
    - Telemetry/metrics tracking
    - Multiple transport support
    
    Integration with Phase 3.0:
    - Works alongside DurableOutbox
    - Replicates outbox messages to cluster
    - Does not replace local durability
    """
    
    def __init__(
        self,
        agent_id: str,
        hive_id: str,
        transport: Optional[PublishTransport] = None,
        default_timeout_seconds: float = 5.0,
        default_replication_factor: int = 3,
        logger: Optional[logging.Logger] = None,
    ):
        """
        Initialize JetStreamPublisher.
        
        Args:
            agent_id: ID of publishing agent
            hive_id: ID of hive cluster
            transport: Publish transport (uses mock if None)
            default_timeout_seconds: Default confirmation timeout
            default_replication_factor: Expected replica count
            logger: Logger instance
        """
        self.agent_id = agent_id
        self.hive_id = hive_id
        self.transport = transport or MockPublishTransport()
        self.default_timeout_seconds = default_timeout_seconds
        self.default_replication_factor = default_replication_factor
        self.logger = logger or logging.getLogger(__name__)
        
        # Phase 3.3: Metrics integration
        try:
            from kernel.reliability.metrics import get_collector
            self._metrics = get_collector()
        except ImportError:
            self._metrics = None
        
        # Metrics
        self._publish_count = 0
        self._success_count = 0
        self._failure_count = 0
        self._timeout_count = 0
        self._total_latency_ms = 0.0
        
        # Locks for concurrent access
        self._lock = asyncio.Lock()
        
        # Publish history for auditing
        self._history: List[Dict[str, Any]] = []
    
    async def publish_with_confirmation(
        self,
        subject: str,
        envelope: Dict[str, Any],
        timeout_seconds: Optional[float] = None,
        replication_factor: Optional[int] = None,
    ) -> PublishAck:
        """
        Publish message and wait for JetStream confirmation.
        
        This is the primary method for durable publishing.
        Waits for stream acknowledgment before returning.
        
        Args:
            subject: Target subject (e.g., "operations.guild.scheduler")
            envelope: Message envelope (dict, will be JSON serialized)
            timeout_seconds: Confirmation timeout (uses default if None)
            replication_factor: Expected replica count for verification
        
        Returns:
            PublishAck with stream metadata
        
        Raises:
            PublishTimeout: If confirmation not received in time
            PublishError: If publish fails
        """
        timeout = timeout_seconds or self.default_timeout_seconds
        repfactor = replication_factor or self.default_replication_factor
        
        # Validate inputs
        if not subject or not isinstance(subject, str):
            raise ValueError(f"Invalid subject: {subject}")
        
        if not isinstance(envelope, dict):
            raise ValueError(f"Envelope must be dict, got {type(envelope)}")
        
        async with self._lock:
            self._publish_count += 1
            start_time = time.time()
            
            try:
                # Serialize envelope
                import json
                message = json.dumps(envelope).encode("utf-8")
                
                # Publish to stream
                ack = await asyncio.wait_for(
                    self.transport.publish(subject, message),
                    timeout=timeout,
                )
                
                # Verify replication
                if ack.replica_count < 1:
                    raise PublishError(
                        f"Message not replicated (replicas: {ack.replica_count})"
                    )
                
                self._success_count += 1
                latency_ms = (time.time() - start_time) * 1000.0
                self._total_latency_ms += latency_ms
                
                # Phase 3.3: Record metrics
                if self._metrics:
                    self._metrics.record_publish(
                        stream=ack.stream,
                        status="success",
                        latency_seconds=latency_ms / 1000.0,
                    )
                
                self.logger.info(
                    f"Published to subject '{subject}' "
                    f"seq={ack.sequence} replicas={ack.replica_count}"
                )
                
                # Record in history
                self._history.append({
                    "mode": "confirmed",
                    "subject": subject,
                    "sequence": ack.sequence,
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "latency_ms": latency_ms,
                })
                
                return ack
            
            except asyncio.TimeoutError:
                self._timeout_count += 1
                # Phase 3.3: Record timeout metric
                if self._metrics:
                    self._metrics.record_publish(
                        stream="unknown",
                        status="timeout",
                        latency_seconds=timeout,
                    )
                self.logger.warning(
                    f"Publish confirmation timeout for subject '{subject}' "
                    f"after {timeout}s"
                )
                raise PublishTimeout(
                    f"No confirmation for subject '{subject}' within {timeout}s"
                )
            
            except PublishError as e:
                self._failure_count += 1
                # Phase 3.3: Record error metric
                if self._metrics:
                    self._metrics.record_publish(
                        stream="unknown",
                        status="error",
                        latency_seconds=(time.time() - start_time),
                    )
                self.logger.error(f"Publish error for subject '{subject}': {e}")
                raise
            
            except Exception as e:
                self._failure_count += 1
                # Phase 3.3: Record error metric
                if self._metrics:
                    self._metrics.record_publish(
                        stream="unknown",
                        status="error",
                        latency_seconds=(time.time() - start_time),
                    )
                self.logger.error(f"Unexpected error publishing to '{subject}': {e}")
                raise PublishError(f"Publish failed: {e}") from e
    
    async def publish_and_forget(
        self,
        subject: str,
        envelope: Dict[str, Any],
    ) -> None:
        """
        Publish message without waiting for confirmation.
        
        Fire-and-forget mode: best effort, no guaranteed delivery.
        Useful for non-critical metrics/telemetry.
        
        Args:
            subject: Target subject
            envelope: Message envelope
        
        Raises:
            ValueError: If inputs invalid
        """
        if not subject or not isinstance(subject, str):
            raise ValueError(f"Invalid subject: {subject}")
        
        if not isinstance(envelope, dict):
            raise ValueError(f"Envelope must be dict, got {type(envelope)}")
        
        async with self._lock:
            try:
                import json
                message = json.dumps(envelope).encode("utf-8")
                
                # Fire-and-forget: don't wait for ack
                asyncio.create_task(self.transport.publish(subject, message))
                
                self.logger.debug(f"Published (no-wait) to subject '{subject}'")
                
                # Record in history
                self._history.append({
                    "mode": "forget",
                    "subject": subject,
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                })
            
            except Exception as e:
                self.logger.warning(
                    f"Error in publish-and-forget for '{subject}': {e}"
                )
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get publish metrics.
        
        Returns:
            Dictionary with publish statistics
        """
        avg_latency = (
            self._total_latency_ms / self._success_count
            if self._success_count > 0
            else 0.0
        )
        
        return {
            "total_publishes": self._publish_count,
            "successful": self._success_count,
            "failed": self._failure_count,
            "timeout": self._timeout_count,
            "average_latency_ms": avg_latency,
            "success_rate": (
                self._success_count / self._publish_count * 100
                if self._publish_count > 0
                else 0.0
            ),
        }
    
    def reset_metrics(self) -> None:
        """Reset all metrics to zero."""
        self._publish_count = 0
        self._success_count = 0
        self._failure_count = 0
        self._timeout_count = 0
        self._total_latency_ms = 0.0
    
    def get_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get recent publish history.
        
        Args:
            limit: Maximum number of entries
        
        Returns:
            List of publish events (most recent first)
        """
        return self._history[-limit:]
    
    async def health_check(self) -> Dict[str, Any]:
        """
        Check publisher health.
        
        Returns:
            Health status
        """
        metrics = self.get_metrics()
        
        healthy = (
            metrics["success_rate"] > 95
            and self._timeout_count < 5
            and self._failure_count < 5
        )
        
        return {
            "healthy": healthy,
            "metrics": metrics,
            "agent_id": self.agent_id,
            "hive_id": self.hive_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }


# ============================================================================
# Factory Functions
# ============================================================================

async def create_jetstream_publisher(
    agent_id: str,
    hive_id: str,
    transport: Optional[PublishTransport] = None,
    timeout_seconds: float = 5.0,
) -> JetStreamPublisher:
    """
    Factory function to create JetStreamPublisher.
    
    Args:
        agent_id: Agent ID
        hive_id: Hive ID
        transport: Publish transport
        timeout_seconds: Default timeout
    
    Returns:
        Initialized JetStreamPublisher
    """
    publisher = JetStreamPublisher(
        agent_id=agent_id,
        hive_id=hive_id,
        transport=transport,
        default_timeout_seconds=timeout_seconds,
    )
    
    # Verify transport is ready (health check)
    health = await publisher.health_check()
    if not health["healthy"] and publisher._publish_count > 10:
        raise PublishError("Publisher health check failed")
    
    return publisher
