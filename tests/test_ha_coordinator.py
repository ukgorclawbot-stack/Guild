#!/usr/bin/env python3
"""Tests for HA coordinator event queue and idempotency layer."""

import pytest
import asyncio
from datetime import datetime, timezone
import time
from core.events.event_queue import (
    LocalEventQueue,
    QueuedEvent,
    EventStatus,
    get_local_event_queue,
)
from core.events.idempotency import (
    IdempotencyLayer,
    IdempotencyRecord,
    get_idempotency_layer,
)


class TestQueuedEvent:
    """Test QueuedEvent functionality."""

    def test_event_not_expired(self):
        """Test event hasn't expired."""
        now = datetime.now(timezone.utc).timestamp()
        event = QueuedEvent(
            event_id="test_1",
            event_type="incident_detected",
            payload={"severity": "critical"},
            created_at=now,
            ttl_seconds=3600,
        )
        assert not event.is_expired()

    def test_event_expired(self):
        """Test event has expired."""
        now = datetime.now(timezone.utc).timestamp()
        event = QueuedEvent(
            event_id="test_1",
            event_type="incident_detected",
            payload={"severity": "critical"},
            created_at=now - 7200,  # 2 hours ago
            ttl_seconds=3600,  # 1 hour TTL
        )
        assert event.is_expired()

    def test_event_should_retry(self):
        """Test retry logic."""
        event = QueuedEvent(
            event_id="test_1",
            event_type="incident_detected",
            payload={},
            created_at=datetime.now(timezone.utc).timestamp(),
            ttl_seconds=3600,
            max_retries=3,
            status=EventStatus.FAILED,
            retry_count=1,
        )
        assert event.should_retry()

    def test_event_max_retries_reached(self):
        """Test max retries exceeded."""
        event = QueuedEvent(
            event_id="test_1",
            event_type="incident_detected",
            payload={},
            created_at=datetime.now(timezone.utc).timestamp(),
            ttl_seconds=3600,
            max_retries=3,
            status=EventStatus.FAILED,
            retry_count=3,
        )
        assert not event.should_retry()


class TestLocalEventQueue:
    """Test LocalEventQueue functionality."""

    @pytest.fixture
    def queue(self):
        """Create a fresh queue for each test."""
        return LocalEventQueue()

    def test_enqueue_event(self, queue):
        """Test enqueuing an event."""
        success, error = queue.enqueue(
            event_id="incident_001",
            event_type="incident_detected",
            payload={"severity": "critical", "service": "api"},
        )
        assert success, error
        assert len(queue.queue) == 1
        assert "incident_001" in queue.event_map

    def test_enqueue_duplicate_processed(self, queue):
        """Test enqueuing duplicate of processed event."""
        # First enqueue and mark as delivered
        queue.enqueue(
            event_id="incident_001",
            event_type="incident_detected",
            payload={"severity": "critical"},
        )
        queue.mark_delivered("incident_001")

        # Try to enqueue same event again
        success, error = queue.enqueue(
            event_id="incident_001",
            event_type="incident_detected",
            payload={"severity": "critical"},
        )
        assert not success
        assert "already processed" in error

    def test_enqueue_duplicate_failed_retry(self, queue):
        """Test enqueuing duplicate of failed event for retry."""
        # First enqueue and mark as failed
        queue.enqueue(
            event_id="incident_001",
            event_type="incident_detected",
            payload={"severity": "critical"},
        )
        queue.mark_failed("incident_001", "Network timeout")

        # Enqueuing same event again should be allowed for retry
        success, error = queue.enqueue(
            event_id="incident_001",
            event_type="incident_detected",
            payload={"severity": "critical"},
        )
        assert success, error

    def test_enqueue_at_capacity(self, queue):
        """Test enqueuing when at max capacity."""
        # Fill queue to capacity
        for i in range(LocalEventQueue.MAX_QUEUE_SIZE):
            queue.enqueue(
                event_id=f"event_{i}",
                event_type="test",
                payload={},
            )

        # Try to add one more
        success, error = queue.enqueue(
            event_id="overflow",
            event_type="test",
            payload={},
        )
        assert not success
        assert "Queue full" in error

    def test_get_pending_events(self, queue):
        """Test getting pending events."""
        queue.enqueue("event_1", "test", {"data": 1})
        queue.enqueue("event_2", "test", {"data": 2})
        queue.enqueue("event_3", "test", {"data": 3})

        pending = queue.get_pending_events()
        assert len(pending) == 3
        assert all(e.status == EventStatus.PENDING for e in pending)

    def test_mark_processing(self, queue):
        """Test marking event as processing."""
        queue.enqueue("event_1", "test", {})

        result = queue.mark_processing("event_1")
        assert result is True

        event = queue.get_event("event_1")
        assert event.status == EventStatus.PROCESSING

    def test_mark_delivered(self, queue):
        """Test marking event as delivered."""
        queue.enqueue("event_1", "test", {})

        result = queue.mark_delivered("event_1")
        assert result is True

        event = queue.get_event("event_1")
        assert event.status == EventStatus.DELIVERED
        assert event.delivered_at is not None

    def test_mark_failed_with_retry(self, queue):
        """Test marking event as failed and retry count."""
        queue.enqueue("event_1", "test", {}, max_retries=3)

        queue.mark_failed("event_1", "Network error")
        event = queue.get_event("event_1")
        assert event.status == EventStatus.FAILED
        assert event.retry_count == 1
        assert event.last_error == "Network error"
        assert event.should_retry()

        # Fail again
        queue.mark_failed("event_1", "Still failing")
        assert event.retry_count == 2
        assert event.should_retry()

        # Fail to max
        queue.mark_failed("event_1", "Max retries")
        assert event.retry_count == 3
        assert not event.should_retry()

    @pytest.mark.asyncio
    async def test_process_events(self, queue):
        """Test async event processing."""
        queue.enqueue("event_1", "test", {"value": 1})
        queue.enqueue("event_2", "test", {"value": 2})
        queue.enqueue("event_3", "test", {"value": 3})

        processed_ids = []

        async def mock_handler(event: QueuedEvent) -> bool:
            """Mock handler that succeeds."""
            processed_ids.append(event.event_id)
            await asyncio.sleep(0.01)  # Simulate processing
            return True

        delivered, failed, skipped = await queue.process_events(mock_handler)

        assert delivered == 3
        assert failed == 0
        assert skipped == 0
        assert len(processed_ids) == 3

    @pytest.mark.asyncio
    async def test_process_events_with_failure(self, queue):
        """Test event processing with some failures."""
        queue.enqueue("event_1", "test", {})
        queue.enqueue("event_2", "test", {})
        queue.enqueue("event_3", "test", {})

        async def partial_handler(event: QueuedEvent) -> bool:
            """Handler that fails on event_2."""
            if event.event_id == "event_2":
                return False
            return True

        delivered, failed, skipped = await queue.process_events(partial_handler)

        assert delivered == 2
        assert failed == 1
        assert skipped == 0

    @pytest.mark.asyncio
    async def test_process_events_timeout(self, queue):
        """Test event processing with timeout."""
        queue.enqueue("event_1", "test", {})

        async def slow_handler(event: QueuedEvent) -> bool:
            """Handler that times out."""
            await asyncio.sleep(10)  # Longer than timeout
            return True

        delivered, failed, skipped = await queue.process_events(
            slow_handler,
            timeout_seconds=0.1,
        )

        assert delivered == 0
        assert failed == 1

    def test_get_event(self, queue):
        """Test getting event by ID."""
        queue.enqueue("event_1", "test", {"key": "value"})

        event = queue.get_event("event_1")
        assert event is not None
        assert event.event_id == "event_1"
        assert event.payload == {"key": "value"}

    def test_get_nonexistent_event(self, queue):
        """Test getting non-existent event."""
        event = queue.get_event("nonexistent")
        assert event is None

    def test_get_stats(self, queue):
        """Test queue statistics."""
        queue.enqueue("event_1", "test", {})
        queue.mark_delivered("event_1")

        queue.enqueue("event_2", "test", {})
        queue.mark_delivered("event_2")

        queue.enqueue("event_3", "test", {})
        queue.mark_failed("event_3", "Error")

        stats = queue.get_stats()
        assert stats["queue_size"] == 3
        assert stats["max_capacity"] == LocalEventQueue.MAX_QUEUE_SIZE
        assert "status_counts" in stats

    def test_cleanup(self, queue):
        """Test cleanup of expired events."""
        now = datetime.now(timezone.utc).timestamp()

        # Add active event
        queue.enqueue("active", "test", {})

        # Add expired event
        queue.enqueue("expired", "test", {}, ttl_seconds=1)
        queue.queue[-1].created_at = now - 7200  # 2 hours ago

        removed = queue.cleanup()
        assert removed == 1
        assert queue.get_event("active") is not None
        assert queue.get_event("expired") is None

    def test_list_events(self, queue):
        """Test listing events."""
        queue.enqueue("event_1", "type_a", {})
        queue.enqueue("event_2", "type_b", {})
        queue.enqueue("event_3", "type_a", {})

        queue.mark_delivered("event_1")
        queue.mark_failed("event_2", "Error")

        # List pending
        pending = queue.list_events(status=EventStatus.PENDING)
        assert len(pending) == 1
        assert pending[0]["event_id"] == "event_3"

        # List all
        all_events = queue.list_events(limit=100)
        assert len(all_events) == 3


class TestIdempotencyLayer:
    """Test IdempotencyLayer functionality."""

    @pytest.fixture
    def layer(self):
        """Create a fresh layer for each test."""
        return IdempotencyLayer()

    def test_compute_hash(self):
        """Test hash computation."""
        payload = {"user_id": 123, "action": "purchase"}
        hash1 = IdempotencyLayer.compute_hash(payload)
        hash2 = IdempotencyLayer.compute_hash(payload)

        assert hash1 == hash2  # Same payload = same hash
        assert isinstance(hash1, str)
        assert len(hash1) == 64  # SHA256 hex is 64 chars

    def test_compute_hash_order_invariant(self):
        """Test that hash is order-invariant for dict."""
        dict1 = {"a": 1, "b": 2}
        dict2 = {"b": 2, "a": 1}

        hash1 = IdempotencyLayer.compute_hash(dict1)
        hash2 = IdempotencyLayer.compute_hash(dict2)

        assert hash1 == hash2

    def test_record_success(self, layer):
        """Test recording successful request."""
        request = {"incident_id": "001", "severity": "high"}
        response = {"success": True, "processed": True}

        result = layer.record_success(
            idempotency_key="key_001",
            request_body=request,
            response=response,
        )

        assert result is True
        assert "key_001" in layer.records

    def test_check_idempotency_miss(self, layer):
        """Test idempotency check miss (new request)."""
        request = {"incident_id": "001"}

        is_duplicate, response = layer.check_idempotency(
            idempotency_key="key_001",
            request_body=request,
        )

        assert not is_duplicate
        assert response is None

    def test_check_idempotency_hit(self, layer):
        """Test idempotency check hit (duplicate)."""
        request = {"incident_id": "001"}
        cached_response = {"success": True, "cached": True}

        layer.record_success("key_001", request, cached_response)

        is_duplicate, response = layer.check_idempotency(
            idempotency_key="key_001",
            request_body=request,
        )

        assert is_duplicate is True
        assert response == cached_response

    def test_check_idempotency_changed_request(self, layer):
        """Test idempotency with changed request body."""
        request1 = {"incident_id": "001"}
        request2 = {"incident_id": "002"}  # Different
        cached_response = {"success": True}

        layer.record_success("key_001", request1, cached_response)

        # Check with different request
        is_duplicate, response = layer.check_idempotency(
            idempotency_key="key_001",
            request_body=request2,
        )

        assert is_duplicate is False  # Should not match
        assert response is None

    def test_check_idempotency_expired(self, layer):
        """Test idempotency with expired record."""
        now = datetime.now(timezone.utc).timestamp()
        request = {"incident_id": "001"}
        cached_response = {"success": True}

        layer.record_success(
            "key_001",
            request,
            cached_response,
            ttl_seconds=1,  # 1 second TTL
        )

        # Simulate expiration
        record = layer.records["key_001"]
        record.created_at = now - 7200  # 2 hours ago

        is_duplicate, response = layer.check_idempotency(
            idempotency_key="key_001",
            request_body=request,
        )

        assert is_duplicate is False
        assert response is None
        assert "key_001" not in layer.records  # Should be cleaned up

    def test_delete_record(self, layer):
        """Test deleting idempotency record."""
        layer.record_success("key_001", {}, {})

        result = layer.delete_record("key_001")
        assert result is True
        assert "key_001" not in layer.records

    def test_delete_nonexistent_record(self, layer):
        """Test deleting non-existent record."""
        result = layer.delete_record("nonexistent")
        assert result is False

    def test_get_stats(self, layer):
        """Test stats generation."""
        layer.record_success("key_001", {}, {})
        layer.record_success("key_002", {}, {})

        stats = layer.get_stats()
        assert stats["total_records"] == 2
        assert stats["max_capacity"] == IdempotencyLayer.MAX_RECORDS
        assert stats["capacity_used_percent"] == pytest.approx(
            2 / IdempotencyLayer.MAX_RECORDS * 100, abs=0.01
        )

    def test_cleanup(self, layer):
        """Test cleanup of expired records."""
        now = datetime.now(timezone.utc).timestamp()

        # Active record
        layer.record_success("key_001", {}, {}, ttl_seconds=3600)

        # Expired record
        layer.record_success("key_002", {}, {}, ttl_seconds=1)
        record = layer.records["key_002"]
        record.created_at = now - 7200

        removed = layer.cleanup()
        assert removed == 1
        assert "key_001" in layer.records
        assert "key_002" not in layer.records


class TestGlobalSingletons:
    """Test global singleton instances."""

    def test_event_queue_singleton(self):
        """Test event queue is a singleton."""
        queue1 = get_local_event_queue()
        queue2 = get_local_event_queue()

        assert queue1 is queue2

    def test_idempotency_layer_singleton(self):
        """Test idempotency layer is a singleton."""
        layer1 = get_idempotency_layer()
        layer2 = get_idempotency_layer()

        assert layer1 is layer2


class TestHACoordinatorIntegration:
    """Integration tests for HA coordinator components."""

    @pytest.mark.asyncio
    async def test_failure_recovery_workflow(self):
        """Test event queue in failure and recovery scenario."""
        queue = LocalEventQueue()

        # 1. Enqueue incident event during coordinator unavailability
        queue.enqueue(
            event_id="incident_001",
            event_type="incident_detected",
            payload={"severity": "critical", "service": "api"},
        )

        # 2. Attempt processing (fails)
        async def unreliable_handler(event: QueuedEvent) -> bool:
            # Simulates network error
            if event.retry_count == 0:
                return False
            return True

        delivered, failed, skipped = await queue.process_events(unreliable_handler)
        assert delivered == 0
        assert failed == 1

        # 3. Verify retry is available
        pending = queue.get_pending_events()
        assert len(pending) == 1
        assert pending[0].should_retry()

        # 4. Retry succeeds
        delivered, failed, skipped = await queue.process_events(unreliable_handler)
        assert delivered == 1
        assert failed == 0

    def test_idempotency_prevents_duplicates(self):
        """Test idempotency prevents duplicate processing."""
        layer = IdempotencyLayer()

        request = {
            "incident_id": "incident_001",
            "severity": "critical",
        }
        response = {
            "success": True,
            "processed": True,
            "timestamp": "2026-03-28T12:00:00Z",
        }

        # First request
        layer.record_success("incident_001", request, response)

        # Duplicate request
        is_dup, cached = layer.check_idempotency("incident_001", request)
        assert is_dup is True
        assert cached == response

        # Different request with same key should not match
        different_request = {"incident_id": "incident_002", "severity": "high"}
        is_dup, cached = layer.check_idempotency("incident_001", different_request)
        assert is_dup is False
