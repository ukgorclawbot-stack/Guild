#!/usr/bin/env python3
"""
Event Queue - Local persistent queue for High Availability coordinator.

Enables:
- Reliable event buffering during coordinator unavailability
- FIFO processing with retry logic
- Idempotency via event deduplication
- Async event processing
- Graceful overflow handling with TTL

Phase 2B Tier 1: HA coordinator foundation for incident event reliability
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Callable, Awaitable
from enum import Enum
import json
import logging
import asyncio
from collections import deque

logger = logging.getLogger(__name__)


class EventStatus(str, Enum):
    """Event processing status."""

    PENDING = "pending"
    PROCESSING = "processing"
    DELIVERED = "delivered"
    FAILED = "failed"
    EXPIRED = "expired"


@dataclass
class QueuedEvent:
    """Event in the local queue with tracking metadata."""

    event_id: str
    event_type: str
    payload: Dict[str, Any]
    created_at: float  # Unix timestamp
    ttl_seconds: int = 3600  # Default 1 hour
    max_retries: int = 3
    retry_count: int = 0
    status: EventStatus = EventStatus.PENDING
    last_error: Optional[str] = None
    delivered_at: Optional[float] = None

    def is_expired(self, now: Optional[float] = None) -> bool:
        """Check if event has expired."""
        if now is None:
            now = datetime.now(timezone.utc).timestamp()

        age = now - self.created_at
        return age > self.ttl_seconds

    def should_retry(self) -> bool:
        """Check if event should be retried."""
        return self.status == EventStatus.FAILED and self.retry_count < self.max_retries

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "payload": self.payload,
            "created_at": datetime.fromtimestamp(
                self.created_at, tz=timezone.utc
            ).isoformat(),
            "status": self.status.value,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "last_error": self.last_error,
        }


class LocalEventQueue:
    """Local persistent queue for event buffering during HA coordinator unavailability."""

    MAX_QUEUE_SIZE = 10000
    CLEANUP_INTERVAL_SECONDS = 300  # 5 minutes

    def __init__(self):
        """Initialize local event queue."""
        self.queue: deque[QueuedEvent] = deque(maxlen=self.MAX_QUEUE_SIZE)
        self.event_map: Dict[str, QueuedEvent] = {}  # For quick lookups
        self.last_cleanup = datetime.now(timezone.utc).timestamp()
        self.processing_lock = asyncio.Lock()

    def enqueue(
        self,
        event_id: str,
        event_type: str,
        payload: Dict[str, Any],
        ttl_seconds: int = 3600,
        max_retries: int = 3,
    ) -> tuple[bool, Optional[str]]:
        """Enqueue an event.

        Args:
            event_id: Unique event identifier
            event_type: Type of event (e.g., 'incident_detected')
            payload: Event payload
            ttl_seconds: Time-to-live before expiration
            max_retries: Maximum retry attempts

        Returns:
            (success, error_message)
        """
        # Check for duplicates (idempotency)
        if event_id in self.event_map:
            existing = self.event_map[event_id]
            if existing.status in (EventStatus.DELIVERED, EventStatus.PROCESSING):
                return False, f"Event {event_id} already processed"
            # Allow retry of failed events

        # Check queue capacity
        if len(self.queue) >= self.MAX_QUEUE_SIZE:
            return False, f"Queue full: maximum {self.MAX_QUEUE_SIZE} events"

        # Create event
        event = QueuedEvent(
            event_id=event_id,
            event_type=event_type,
            payload=payload,
            created_at=datetime.now(timezone.utc).timestamp(),
            ttl_seconds=ttl_seconds,
            max_retries=max_retries,
        )

        # Add to queue and map
        self.queue.append(event)
        self.event_map[event_id] = event

        logger.debug(f"Enqueued event {event_id} (type={event_type})")
        return True, None

    def get_pending_events(self, limit: int = 100) -> List[QueuedEvent]:
        """Get pending events ready for processing.

        Args:
            limit: Maximum events to return

        Returns:
            List of pending QueuedEvent objects
        """
        self._cleanup_if_needed()

        pending = []
        for event in self.queue:
            if event.is_expired():
                event.status = EventStatus.EXPIRED
                continue

            if event.status == EventStatus.PENDING or event.should_retry():
                pending.append(event)

                if len(pending) >= limit:
                    break

        return pending

    def mark_processing(self, event_id: str) -> bool:
        """Mark event as being processed.

        Args:
            event_id: Event identifier

        Returns:
            True if marked, False if event not found
        """
        event = self.event_map.get(event_id)
        if event:
            event.status = EventStatus.PROCESSING
            return True
        return False

    def mark_delivered(self, event_id: str) -> bool:
        """Mark event as successfully delivered.

        Args:
            event_id: Event identifier

        Returns:
            True if marked, False if event not found
        """
        event = self.event_map.get(event_id)
        if event:
            event.status = EventStatus.DELIVERED
            event.delivered_at = datetime.now(timezone.utc).timestamp()
            logger.debug(f"Event {event_id} delivered successfully")
            return True
        return False

    def mark_failed(self, event_id: str, error: Optional[str] = None) -> bool:
        """Mark event as failed with retry logic.

        Args:
            event_id: Event identifier
            error: Error message

        Returns:
            True if marked, False if event not found
        """
        event = self.event_map.get(event_id)
        if event:
            event.status = EventStatus.FAILED
            event.last_error = error
            event.retry_count += 1

            if event.retry_count >= event.max_retries:
                logger.warning(f"Event {event_id} exceeded max retries: {error}")
            else:
                logger.debug(
                    f"Event {event_id} failed, retry {event.retry_count}/{event.max_retries}: {error}"
                )

            return True
        return False

    async def process_events(
        self,
        handler: Callable[[QueuedEvent], Awaitable[bool]],
        batch_size: int = 10,
        timeout_seconds: float = 30.0,
    ) -> tuple[int, int, int]:
        """Process pending events with a handler.

        Args:
            handler: Async function that processes an event and returns success bool
            batch_size: Number of events to process in parallel
            timeout_seconds: Timeout per event

        Returns:
            (delivered, failed, skipped) - event counts
        """
        async with self.processing_lock:
            pending = self.get_pending_events(limit=batch_size * 10)

            if not pending:
                return 0, 0, 0

            delivered = 0
            failed = 0

            # Process in batches
            for i in range(0, len(pending), batch_size):
                batch = pending[i : i + batch_size]

                # Process batch in parallel
                tasks = []
                for event in batch:
                    if event.status == EventStatus.EXPIRED:
                        continue

                    self.mark_processing(event.event_id)
                    tasks.append(self._process_event(event, handler, timeout_seconds))

                if tasks:
                    results = await asyncio.gather(*tasks, return_exceptions=True)

                    for event, result in zip(batch, results):
                        if isinstance(result, Exception):
                            self.mark_failed(
                                event.event_id, f"Exception: {str(result)}"
                            )
                            failed += 1
                        elif result:
                            self.mark_delivered(event.event_id)
                            delivered += 1
                        else:
                            self.mark_failed(event.event_id)
                            failed += 1

            skipped = len(pending) - delivered - failed
            return delivered, failed, skipped

    async def _process_event(
        self,
        event: QueuedEvent,
        handler: Callable[[QueuedEvent], Awaitable[bool]],
        timeout_seconds: float,
    ) -> bool:
        """Process single event with timeout."""
        try:
            result = await asyncio.wait_for(
                handler(event),
                timeout=timeout_seconds,
            )
            return result
        except asyncio.TimeoutError:
            self.mark_failed(event.event_id, "Processing timeout")
            return False
        except Exception as e:
            self.mark_failed(event.event_id, str(e))
            return False

    def get_event(self, event_id: str) -> Optional[QueuedEvent]:
        """Get an event by ID.

        Args:
            event_id: Event identifier

        Returns:
            QueuedEvent or None
        """
        return self.event_map.get(event_id)

    def get_stats(self) -> Dict[str, Any]:
        """Get queue statistics.

        Returns:
            Dictionary with stats
        """
        self._cleanup_if_needed()

        status_counts = {}
        for event in self.queue:
            status = event.status.value
            status_counts[status] = status_counts.get(status, 0) + 1

        return {
            "queue_size": len(self.queue),
            "max_capacity": self.MAX_QUEUE_SIZE,
            "capacity_used_percent": round(
                100 * len(self.queue) / self.MAX_QUEUE_SIZE, 1
            ),
            "status_counts": status_counts,
            "oldest_event_age_seconds": self._get_oldest_event_age(),
        }

    def _get_oldest_event_age(self) -> Optional[float]:
        """Get age of oldest event in queue."""
        if not self.queue:
            return None

        now = datetime.now(timezone.utc).timestamp()
        oldest = min((e.created_at for e in self.queue), default=now)
        return now - oldest

    def _cleanup_if_needed(self) -> None:
        """Clean up expired events periodically."""
        now = datetime.now(timezone.utc).timestamp()

        if (now - self.last_cleanup) < self.CLEANUP_INTERVAL_SECONDS:
            return

        # Remove expired events
        expired_ids = [event.event_id for event in self.queue if event.is_expired(now)]

        for event_id in expired_ids:
            if event_id in self.event_map:
                del self.event_map[event_id]

        if expired_ids:
            logger.debug(f"Cleaned up {len(expired_ids)} expired events from queue")

        self.last_cleanup = now

    def cleanup(self) -> int:
        """Force cleanup of expired events.

        Returns:
            Number of events removed
        """
        now = datetime.now(timezone.utc).timestamp()
        expired_ids = [event.event_id for event in self.queue if event.is_expired(now)]

        for event_id in expired_ids:
            if event_id in self.event_map:
                del self.event_map[event_id]

        self.last_cleanup = now
        return len(expired_ids)

    def list_events(
        self, status: Optional[EventStatus] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """List events in queue.

        Args:
            status: Optional filter by status
            limit: Maximum events to return

        Returns:
            List of event dicts
        """
        result = []
        for event in self.queue:
            if status and event.status != status:
                continue

            result.append(event.to_dict())

            if len(result) >= limit:
                break

        return result


# Global singleton instance
_local_event_queue: Optional[LocalEventQueue] = None


def get_local_event_queue() -> LocalEventQueue:
    """Get or create the global local event queue.

    Returns:
        LocalEventQueue instance
    """
    global _local_event_queue

    if _local_event_queue is None:
        _local_event_queue = LocalEventQueue()

    return _local_event_queue
