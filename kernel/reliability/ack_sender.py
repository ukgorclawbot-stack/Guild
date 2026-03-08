"""ACK envelope generation and sending for Phase 3.1 reliability.

This module handles the generation and delivery of acknowledgment envelopes
when messages are successfully processed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger


def _utc_now() -> datetime:
    """Get current UTC time."""
    return datetime.now(timezone.utc)


def _iso_now() -> str:
    """Get current time as ISO 8601 string."""
    return _utc_now().isoformat()


@dataclass
class AckEnvelope:
    """Acknowledgment envelope for operation completion.
    
    Attributes:
        message_id: Unique ID for this ACK message
        original_message_id: ID of the message being acknowledged
        original_topic: Topic where original message came from
        ack_status: One of "received", "processed", or "failed"
        error_message: Error details if ack_status is "failed"
        error_code: Error code if ack_status is "failed"
        processing_duration_ms: Time taken to process (if processed)
        metadata: Optional metadata from processing
        trace_id: Trace ID for correlation
        emitted_utc: When the ACK was emitted
    """
    message_id: str
    original_message_id: str
    original_topic: str
    ack_status: str  # "received", "processed", or "failed"
    error_message: Optional[str] = None
    error_code: Optional[str] = None
    processing_duration_ms: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None
    trace_id: Optional[str] = None
    emitted_utc: Optional[str] = None
    
    def __post_init__(self) -> None:
        """Validate and normalize fields."""
        if self.ack_status not in ("received", "processed", "failed"):
            raise ValueError(f"Invalid ack_status: {self.ack_status}")
        
        if not self.trace_id:
            import uuid
            self.trace_id = str(uuid.uuid4())
        
        if not self.emitted_utc:
            self.emitted_utc = _iso_now()
        
        if not self.message_id:
            import uuid
            self.message_id = f"ack-{uuid.uuid4()}"
    
    def to_envelope_dict(
        self,
        agent_id: str,
        hive_id: str,
        transport: str = "nats"
    ) -> Dict[str, Any]:
        """Convert to a full envelope dict for transmission.
        
        Args:
            agent_id: ID of the agent sending the ACK
            hive_id: ID of the hive
            transport: Transport mechanism (default "nats")
            
        Returns:
            Full envelope dict ready for transmission
        """
        return {
            "schemaName": "OperationAck",
            "schemaVersion": "1.0.0",
            "kind": "operation-ack",
            "topic": f"{self.original_topic}.ack",
            "message_id": self.message_id,
            "emitted_utc": self.emitted_utc,
            "trace_id": self.trace_id,
            "correlation_id": None,
            "payload": {
                "original_message_id": self.original_message_id,
                "original_topic": self.original_topic,
                "ack_status": self.ack_status,
                "error_message": self.error_message,
                "error_code": self.error_code,
                "processing_duration_ms": self.processing_duration_ms,
                "metadata": self.metadata or {},
            },
            "source": {
                "agent_id": agent_id,
                "hive_id": hive_id,
                "transport": transport,
            },
        }
    
    @classmethod
    def received(
        cls,
        original_message_id: str,
        original_topic: str,
        trace_id: Optional[str] = None,
    ) -> AckEnvelope:
        """Create an ACK for message receipt.
        
        Args:
            original_message_id: ID of the message received
            original_topic: Topic where message came from
            trace_id: Optional trace ID for correlation
            
        Returns:
            AckEnvelope with status "received"
        """
        return cls(
            message_id="",  # Will be generated
            original_message_id=original_message_id,
            original_topic=original_topic,
            ack_status="received",
            trace_id=trace_id,
        )
    
    @classmethod
    def processed(
        cls,
        original_message_id: str,
        original_topic: str,
        processing_duration_ms: int,
        metadata: Optional[Dict[str, Any]] = None,
        trace_id: Optional[str] = None,
    ) -> AckEnvelope:
        """Create an ACK for successful message processing.
        
        Args:
            original_message_id: ID of the message processed
            original_topic: Topic where message came from
            processing_duration_ms: Time taken to process
            metadata: Optional metadata from processing
            trace_id: Optional trace ID for correlation
            
        Returns:
            AckEnvelope with status "processed"
        """
        return cls(
            message_id="",  # Will be generated
            original_message_id=original_message_id,
            original_topic=original_topic,
            ack_status="processed",
            processing_duration_ms=processing_duration_ms,
            metadata=metadata,
            trace_id=trace_id,
        )
    
    @classmethod
    def failed(
        cls,
        original_message_id: str,
        original_topic: str,
        error_message: str,
        error_code: Optional[str] = None,
        processing_duration_ms: Optional[int] = None,
        trace_id: Optional[str] = None,
    ) -> AckEnvelope:
        """Create an ACK for processing failure.
        
        Args:
            original_message_id: ID of the message that failed
            original_topic: Topic where message came from
            error_message: Description of the error
            error_code: Optional error code
            processing_duration_ms: Time spent before failure
            trace_id: Optional trace ID for correlation
            
        Returns:
            AckEnvelope with status "failed"
        """
        return cls(
            message_id="",  # Will be generated
            original_message_id=original_message_id,
            original_topic=original_topic,
            ack_status="failed",
            error_message=error_message,
            error_code=error_code,
            processing_duration_ms=processing_duration_ms,
            trace_id=trace_id,
        )


class AckSender:
    """Sends acknowledgment envelopes for processed messages.
    
    This component handles delivery of ACK envelopes back to the sender
    after a message has been processed (or failed processing).
    """
    
    def __init__(self, agent_id: str, hive_id: str):
        """Initialize the ACK sender.
        
        Args:
            agent_id: ID of this agent
            hive_id: ID of the hive containing this agent
        """
        self.agent_id = agent_id
        self.hive_id = hive_id
        self._transports: Dict[str, Any] = {}
    
    def register_transport(self, name: str, send_func: Any) -> None:
        """Register a transport for sending ACKs.
        
        Args:
            name: Transport name (e.g., "nats", "bus")
            send_func: Async function(envelope_dict) to send ACK
        """
        self._transports[name] = send_func
    
    async def send_ack(
        self,
        ack_envelope: AckEnvelope,
        transport: str = "nats"
    ) -> bool:
        """Send an acknowledgment envelope.
        
        Args:
            ack_envelope: The ACK to send
            transport: Transport to use (default "nats")
            
        Returns:
            True if sent successfully, False if failed
        """
        if transport not in self._transports:
            logger.warning(f"Transport {transport} not registered for ACK sending")
            return False
        
        try:
            envelope_dict = ack_envelope.to_envelope_dict(
                agent_id=self.agent_id,
                hive_id=self.hive_id,
                transport=transport,
            )
            
            send_func = self._transports[transport]
            await send_func(envelope_dict)
            
            logger.debug(
                f"Sent {ack_envelope.ack_status} ACK for message "
                f"{ack_envelope.original_message_id}"
            )
            return True
            
        except Exception as exc:
            logger.warning(
                f"Failed to send ACK for {ack_envelope.original_message_id}: {exc}"
            )
            return False
    
    async def send_received_ack(
        self,
        message_id: str,
        topic: str,
        transport: str = "nats"
    ) -> bool:
        """Send a "received" acknowledgment.
        
        Args:
            message_id: ID of received message
            topic: Topic where message came from
            transport: Transport to use
            
        Returns:
            True if sent successfully
        """
        ack = AckEnvelope.received(message_id, topic)
        return await self.send_ack(ack, transport)
    
    async def send_processed_ack(
        self,
        message_id: str,
        topic: str,
        duration_ms: int,
        metadata: Optional[Dict[str, Any]] = None,
        transport: str = "nats"
    ) -> bool:
        """Send a "processed" acknowledgment.
        
        Args:
            message_id: ID of processed message
            topic: Topic where message came from
            duration_ms: Time taken to process
            metadata: Optional metadata from processing
            transport: Transport to use
            
        Returns:
            True if sent successfully
        """
        ack = AckEnvelope.processed(message_id, topic, duration_ms, metadata)
        return await self.send_ack(ack, transport)
    
    async def send_failed_ack(
        self,
        message_id: str,
        topic: str,
        error_message: str,
        error_code: Optional[str] = None,
        duration_ms: Optional[int] = None,
        transport: str = "nats"
    ) -> bool:
        """Send a "failed" acknowledgment.
        
        Args:
            message_id: ID of failed message
            topic: Topic where message came from
            error_message: Description of error
            error_code: Optional error code
            duration_ms: Time spent before failure
            transport: Transport to use
            
        Returns:
            True if sent successfully
        """
        ack = AckEnvelope.failed(message_id, topic, error_message, error_code, duration_ms)
        return await self.send_ack(ack, transport)


async def create_ack_sender(agent_id: str, hive_id: str) -> AckSender:
    """Factory function to create an AckSender.
    
    Args:
        agent_id: ID of the agent
        hive_id: ID of the hive
        
    Returns:
        Initialized AckSender instance
    """
    return AckSender(agent_id, hive_id)
