"""ACK listener for Phase 3.1 reliability.

This module listens for incoming ACK envelopes and updates the outbox
to mark messages as acknowledged/processed.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from loguru import logger


class AckListener:
    """Listens for acknowledgment envelopes and updates outbox state.
    
    This component monitors incoming ACK envelopes and:
    - Verifies ACK format and content
    - Updates outbox to mark messages as acknowledged
    - Logs ACK receipt for observability
    """
    
    def __init__(self, outbox_mark_acked_func: Callable[[str], Any]):
        """Initialize the ACK listener.
        
        Args:
            outbox_mark_acked_func: Async function(message_id) to mark message as acked
        """
        self.mark_acked_func = outbox_mark_acked_func
        self._acks_received = 0
        self._acks_processed = 0
        self._acks_failed = 0
    
    async def handle_ack_envelope(self, envelope: Dict[str, Any]) -> bool:
        """Handle an incoming ACK envelope.
        
        Args:
            envelope: The ACK envelope dict
            
        Returns:
            True if ACK was processed successfully, False otherwise
        """
        try:
            # Validate envelope structure
            if not isinstance(envelope, dict):
                logger.warning(f"Invalid ACK envelope type: {type(envelope)}")
                self._acks_failed += 1
                return False
            
            # Extract ACK payload
            payload = envelope.get("payload", {})
            if not isinstance(payload, dict):
                logger.warning(f"Invalid ACK payload: {type(payload)}")
                self._acks_failed += 1
                return False
            
            # Get required fields
            original_message_id = payload.get("original_message_id")
            original_topic = payload.get("original_topic")
            ack_status = payload.get("ack_status")
            
            if not all([original_message_id, original_topic, ack_status]):
                logger.warning(
                    f"Missing required fields in ACK: "
                    f"message_id={original_message_id}, "
                    f"topic={original_topic}, status={ack_status}"
                )
                self._acks_failed += 1
                return False
            
            # Validate ACK status
            if ack_status not in ("received", "processed", "failed"):
                logger.warning(f"Invalid ACK status: {ack_status}")
                self._acks_failed += 1
                return False
            
            self._acks_received += 1
            
            # For "processed" and "failed" statuses, mark message as acked in outbox
            # "received" only means it got to the receiver, so we don't mark as acked yet
            if ack_status in ("processed", "failed"):
                try:
                    await self.mark_acked_func(original_message_id)
                    self._acks_processed += 1
                    
                    log_level = logger.warning if ack_status == "failed" else logger.debug
                    error_msg = payload.get("error_message", "")
                    log_level(
                        f"ACK received: message {original_message_id} {ack_status} "
                        f"on topic {original_topic}" +
                        (f" - Error: {error_msg}" if error_msg else "")
                    )
                    
                    return True
                    
                except Exception as mark_exc:
                    logger.warning(
                        f"Failed to mark message {original_message_id} as acked: {mark_exc}"
                    )
                    self._acks_failed += 1
                    return False
            else:
                # "received" status - log but don't update outbox yet
                logger.debug(f"Message {original_message_id} received on {original_topic}")
                return True
                
        except Exception as exc:
            logger.warning(f"Error processing ACK envelope: {exc}")
            self._acks_failed += 1
            return False
    
    def get_stats(self) -> Dict[str, int]:
        """Get ACK listener statistics.
        
        Returns:
            Dict with acks_received, acks_processed, acks_failed counts
        """
        return {
            "acks_received": self._acks_received,
            "acks_processed": self._acks_processed,
            "acks_failed": self._acks_failed,
        }
    
    def reset_stats(self) -> None:
        """Reset ACK statistics counters."""
        self._acks_received = 0
        self._acks_processed = 0
        self._acks_failed = 0


async def create_ack_listener(
    outbox_mark_acked_func: Callable[[str], Any]
) -> AckListener:
    """Factory function to create an AckListener.
    
    Args:
        outbox_mark_acked_func: Async function(message_id) to mark message as acked
        
    Returns:
        Initialized AckListener instance
    """
    return AckListener(outbox_mark_acked_func)
