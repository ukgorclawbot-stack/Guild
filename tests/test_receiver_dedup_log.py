"""
Test suite for ReceiverDedupLog (Phase 3.1)

Tests deduplication logic, persistence, cleanup, and edge cases.
"""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from kernel.reliability import ReceiverDedupLog, DedupEntry, get_dedup_log


@pytest.mark.asyncio
class TestDedupEntry:
    """Test DedupEntry dataclass."""
    
    def test_entry_creation(self):
        """Test creating a dedup entry."""
        entry = DedupEntry(
            message_id="msg-123",
            source_topic="test.topic",
            received_utc="2026-03-06T12:00:00Z"
        )
        
        assert entry.message_id == "msg-123"
        assert entry.source_topic == "test.topic"
        assert entry.received_utc == "2026-03-06T12:00:00Z"
        assert entry.processed is False
    
    def test_entry_to_dict(self):
        """Test serialization to dict."""
        entry = DedupEntry(
            message_id="msg-123",
            source_topic="test.topic",
            received_utc="2026-03-06T12:00:00Z",
            processed=True
        )
        
        data = entry.to_dict()
        assert data["message_id"] == "msg-123"
        assert data["source_topic"] == "test.topic"
        assert data["processed"] is True
    
    def test_entry_from_dict(self):
        """Test deserialization from dict."""
        data = {
            "message_id": "msg-456",
            "source_topic": "another.topic",
            "received_utc": "2026-03-06T13:00:00Z",
            "processed": False
        }
        
        entry = DedupEntry.from_dict(data)
        assert entry.message_id == "msg-456"
        assert entry.source_topic == "another.topic"
        assert entry.processed is False
    
    def test_is_expired(self):
        """Test expiration check."""
        # Entry from 8 days ago
        old_time = datetime.now(timezone.utc) - timedelta(days=8)
        entry = DedupEntry(
            message_id="msg-old",
            source_topic="test.topic",
            received_utc=old_time.isoformat()  # Don't add Z manually
        )
        
        # Should be expired with 7-day TTL
        assert entry.is_expired(ttl_hours=168)  # 7 days
        
        # Should not be expired with 10-day TTL
        assert not entry.is_expired(ttl_hours=240)  # 10 days
    
    def test_not_expired(self):
        """Test that recent entry is not expired."""
        # Entry from 1 hour ago
        recent_time = datetime.now(timezone.utc) - timedelta(hours=1)
        entry = DedupEntry(
            message_id="msg-recent",
            source_topic="test.topic",
            received_utc=recent_time.isoformat()  # Don't add Z manually
        )
        
        # Should not be expired
        assert not entry.is_expired(ttl_hours=168)


@pytest.mark.asyncio
class TestReceiverDedupLog:
    """Test ReceiverDedupLog functionality."""
    
    async def test_initialization(self, tmp_path: Path):
        """Test dedup log initialization."""
        storage_path = tmp_path / "dedup.jsonl"
        dedup = ReceiverDedupLog(
            storage_path=storage_path,
            ttl_hours=24,
            enable_persistence=True
        )
        
        assert dedup.storage_path == storage_path
        assert dedup.ttl_hours == 24
        assert dedup.enable_persistence is True
        
        # Wait for load task
        await asyncio.sleep(0.1)
    
    async def test_record_new_message(self, tmp_path: Path):
        """Test recording a new message."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Record new message
        is_new = await dedup.record_received(
            message_id="msg-001",
            source_topic="test.operation"
        )
        
        assert is_new is True
    
    async def test_detect_duplicate(self, tmp_path: Path):
        """Test duplicate detection."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Record message first time
        await dedup.record_received("msg-002", "test.topic")
        
        # Try to record again - should be duplicate
        is_new = await dedup.record_received("msg-002", "test.topic")
        assert is_new is False
    
    async def test_is_duplicate_check(self, tmp_path: Path):
        """Test is_duplicate method."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Check before recording
        assert await dedup.is_duplicate("msg-003") is False
        
        # Record message
        await dedup.record_received("msg-003", "test.topic")
        
        # Check after recording
        assert await dedup.is_duplicate("msg-003") is True
    
    async def test_mark_processed(self, tmp_path: Path):
        """Test marking message as processed."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Record message
        await dedup.record_received("msg-004", "test.topic")
        
        # Mark as processed
        result = await dedup.mark_processed("msg-004")
        assert result is True
        
        # Verify processed flag
        stats = await dedup.get_stats()
        assert stats["processed_count"] == 1
    
    async def test_mark_processed_nonexistent(self, tmp_path: Path):
        """Test marking nonexistent message."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Try to mark nonexistent message
        result = await dedup.mark_processed("msg-nonexistent")
        assert result is False
    
    async def test_persistence(self, tmp_path: Path):
        """Test that entries persist to disk."""
        storage_path = tmp_path / "dedup.jsonl"
        
        # Create dedup log and add entry
        dedup1 = ReceiverDedupLog(
            storage_path=storage_path,
            enable_persistence=True
        )
        await asyncio.sleep(0.1)
        
        await dedup1.record_received("msg-persist-1", "test.topic")
        await asyncio.sleep(0.1)  # Give time to persist
        
        # Verify file was created
        assert storage_path.exists()
        
        # Create new instance - should load from disk
        dedup2 = ReceiverDedupLog(
            storage_path=storage_path,
            enable_persistence=True
        )
        await asyncio.sleep(0.2)  # Give time to load
        
        # Check that message was loaded
        assert await dedup2.is_duplicate("msg-persist-1") is True
    
    async def test_cleanup_old_entries(self, tmp_path: Path):
        """Test cleanup of expired entries."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False,
            ttl_hours=1  # 1 hour TTL
        )
        await asyncio.sleep(0.1)
        
        # Add old entry (8 hours ago)
        old_time = datetime.now(timezone.utc) - timedelta(hours=8)
        await dedup.record_received("msg-old", "test.topic", old_time)
        
        # Add recent entry
        await dedup.record_received("msg-recent", "test.topic")
        
        # Cleanup with 1-hour TTL
        removed = await dedup.cleanup_old(older_than_hours=1)
        
        # Should remove old entry
        assert removed == 1
        
        # Old entry should be gone
        assert await dedup.is_duplicate("msg-old") is False
        
        # Recent entry should remain
        assert await dedup.is_duplicate("msg-recent") is True
    
    async def test_get_stats(self, tmp_path: Path):
        """Test statistics retrieval."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False,
            ttl_hours=72
        )
        await asyncio.sleep(0.1)
        
        # Add some entries
        await dedup.record_received("msg-1", "test.topic")
        await dedup.record_received("msg-2", "test.topic")
        await dedup.record_received("msg-3", "test.topic")
        
        # Mark one as processed
        await dedup.mark_processed("msg-1")
        
        # Get stats
        stats = await dedup.get_stats()
        
        assert stats["total_entries"] == 3
        assert stats["processed_count"] == 1
        assert stats["pending_count"] == 2
        assert stats["ttl_hours"] == 72
        assert stats["persistence_enabled"] is False
        assert stats["oldest_entry_age_hours"] is not None
    
    async def test_list_entries(self, tmp_path: Path):
        """Test listing dedup entries."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Add entries
        await dedup.record_received("msg-a", "test.topic")
        await asyncio.sleep(0.01)  # Ensure different timestamps
        await dedup.record_received("msg-b", "test.topic")
        await asyncio.sleep(0.01)
        await dedup.record_received("msg-c", "test.topic")
        
        # Mark one as processed
        await dedup.mark_processed("msg-b")
        
        # List all entries
        all_entries = await dedup.list_entries(limit=10)
        assert len(all_entries) == 3
        
        # List processed only
        processed = await dedup.list_entries(limit=10, processed_only=True)
        assert len(processed) == 1
        assert processed[0].message_id == "msg-b"
        
        # List pending only
        pending = await dedup.list_entries(limit=10, pending_only=True)
        assert len(pending) == 2
    
    async def test_list_entries_with_limit(self, tmp_path: Path):
        """Test list entries respects limit."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Add 10 entries
        for i in range(10):
            await dedup.record_received(f"msg-{i}", "test.topic")
        
        # List with limit
        entries = await dedup.list_entries(limit=5)
        assert len(entries) == 5
    
    async def test_multiple_topics(self, tmp_path: Path):
        """Test tracking messages from multiple topics."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Record messages from different topics
        await dedup.record_received("msg-1", "topic.alpha")
        await dedup.record_received("msg-2", "topic.beta")
        await dedup.record_received("msg-3", "topic.gamma")
        
        # All should be tracked
        assert await dedup.is_duplicate("msg-1") is True
        assert await dedup.is_duplicate("msg-2") is True
        assert await dedup.is_duplicate("msg-3") is True
        
        stats = await dedup.get_stats()
        assert stats["total_entries"] == 3


@pytest.mark.asyncio
class TestGetDedupLog:
    """Test get_dedup_log singleton."""
    
    async def test_singleton_creation(self, tmp_path: Path):
        """Test singleton instance creation."""
        # Reset singleton
        import kernel.reliability.receiver_dedup as dedup_module
        dedup_module._dedup_instance = None
        
        # Get instance
        dedup1 = await get_dedup_log(storage_path=tmp_path / "dedup.jsonl")
        assert dedup1 is not None
        
        # Get again - should be same instance
        dedup2 = await get_dedup_log(storage_path=tmp_path / "dedup2.jsonl")
        assert dedup2 is dedup1
        
        # Cleanup
        dedup_module._dedup_instance = None
    
    async def test_singleton_with_custom_ttl(self, tmp_path: Path):
        """Test singleton with custom TTL."""
        # Reset singleton
        import kernel.reliability.receiver_dedup as dedup_module
        dedup_module._dedup_instance = None
        
        # Create with custom TTL
        dedup = await get_dedup_log(
            storage_path=tmp_path / "dedup.jsonl",
            ttl_hours=48
        )
        
        assert dedup.ttl_hours == 48
        
        # Cleanup
        dedup_module._dedup_instance = None


@pytest.mark.asyncio
class TestDedupEdgeCases:
    """Test edge cases and error scenarios."""
    
    async def test_empty_message_id(self, tmp_path: Path):
        """Test handling of empty message ID."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Empty message ID should be tracked (though not recommended)
        await dedup.record_received("", "test.topic")
        assert await dedup.is_duplicate("") is True
    
    async def test_load_corrupted_file(self, tmp_path: Path):
        """Test loading dedup log with corrupted entries."""
        storage_path = tmp_path / "dedup.jsonl"
        
        # Create file with some corrupted entries
        with open(storage_path, 'w') as f:
            f.write('{"message_id": "msg-1", "source_topic": "test", "received_utc": "2026-03-06T12:00:00Z"}\n')
            f.write('this is not json\n')  # Corrupted line
            f.write('{"message_id": "msg-2", "source_topic": "test", "received_utc": "2026-03-06T12:00:00Z"}\n')
        
        # Should load valid entries and skip corrupted
        dedup = ReceiverDedupLog(
            storage_path=storage_path,
            enable_persistence=True
        )
        await asyncio.sleep(0.2)
        
        # Valid entries should be loaded
        assert await dedup.is_duplicate("msg-1") is True
        assert await dedup.is_duplicate("msg-2") is True
    
    async def test_concurrent_access(self, tmp_path: Path):
        """Test concurrent access to dedup log."""
        dedup = ReceiverDedupLog(
            storage_path=tmp_path / "dedup.jsonl",
            enable_persistence=False
        )
        await asyncio.sleep(0.1)
        
        # Concurrent writes
        tasks = [
            dedup.record_received(f"msg-{i}", "test.topic")
            for i in range(100)
        ]
        
        results = await asyncio.gather(*tasks)
        
        # All should be new (no duplicates)
        assert all(results)
        
        # Stats should show 100 entries
        stats = await dedup.get_stats()
        assert stats["total_entries"] == 100
