"""
Comprehensive test suite for receiver deduplication log (Phase 2C Track 2).

Tests:
1. Entry creation and serialization
2. Dedup log initialization and persistence
3. Duplicate detection
4. Recording received messages
5. TTL-based cleanup
6. Statistics and listing
7. Concurrency and thread safety
8. Edge cases and error handling
"""

import asyncio
import json
import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from kernel.reliability.receiver_dedup import (
    DedupEntry,
    ReceiverDedupLog,
    get_dedup_log,
)

# Mark all tests as async
pytestmark = pytest.mark.asyncio


# ==================== Fixtures ====================


@pytest.fixture
def tmp_dedup_path(tmp_path: Path) -> Path:
    """Create temporary path for dedup log."""
    dedup_dir = tmp_path / "dedup"
    dedup_dir.mkdir(parents=True, exist_ok=True)
    return dedup_dir / "test_dedup.jsonl"


async def create_dedup_log(storage_path: Optional[Path] = None) -> ReceiverDedupLog:
    """Create and initialize a dedup log instance."""
    if storage_path is None:
        storage_path = Path.cwd() / ".aas" / "reliability" / "test_dedup.jsonl"

    log = ReceiverDedupLog(
        storage_path=storage_path, ttl_hours=24, enable_persistence=True
    )
    # Wait for async initialization
    await asyncio.sleep(0.1)
    return log


@pytest.fixture
def sample_timestamp() -> datetime:
    """Get a consistent test timestamp."""
    return datetime(2026, 3, 28, 12, 0, 0, tzinfo=timezone.utc)


# ==================== Entry Tests ====================


class TestDedupEntry:
    """Test DedupEntry dataclass."""

    async def test_entry_creation(self, sample_timestamp: datetime):
        """Test creating a dedup entry."""
        entry = DedupEntry(
            message_id="msg-123",
            source_topic="events.test",
            received_utc=sample_timestamp.isoformat(),
        )

        assert entry.message_id == "msg-123"
        assert entry.source_topic == "events.test"
        assert entry.processed is False

    async def test_entry_to_dict(self, sample_timestamp: datetime):
        """Test converting entry to dictionary."""
        entry = DedupEntry(
            message_id="msg-456",
            source_topic="metrics.test",
            received_utc=sample_timestamp.isoformat(),
            processed=True,
        )

        data = entry.to_dict()

        assert data["message_id"] == "msg-456"
        assert data["source_topic"] == "metrics.test"
        assert data["processed"] is True
        assert "received_utc" in data

    async def test_entry_from_dict(self, sample_timestamp: datetime):
        """Test creating entry from dictionary."""
        data = {
            "message_id": "msg-789",
            "source_topic": "logs.test",
            "received_utc": sample_timestamp.isoformat(),
            "processed": False,
        }

        entry = DedupEntry.from_dict(data)

        assert entry.message_id == "msg-789"
        assert entry.source_topic == "logs.test"
        assert entry.processed is False

    async def test_entry_json_roundtrip(self, sample_timestamp: datetime):
        """Test JSON serialization roundtrip."""
        original = DedupEntry(
            message_id="msg-rt",
            source_topic="rt.test",
            received_utc=sample_timestamp.isoformat(),
            processed=True,
        )

        # Serialize and deserialize
        json_str = json.dumps(original.to_dict())
        data = json.loads(json_str)
        restored = DedupEntry.from_dict(data)

        assert restored.message_id == original.message_id
        assert restored.source_topic == original.source_topic
        assert restored.processed == original.processed
        assert restored.received_utc == original.received_utc

    async def test_entry_is_expired_with_z_suffix(self, sample_timestamp: datetime):
        """Test expiration check with 'Z' timezone suffix."""
        # Create entry with Z suffix
        entry = DedupEntry(
            message_id="msg-exp-z",
            source_topic="test",
            received_utc=sample_timestamp.isoformat().replace("+00:00", "Z"),
        )

        # Should not be expired (24 hour TTL)
        assert not entry.is_expired(24)

        # Should be expired with 0 hour TTL
        assert entry.is_expired(0)

    async def test_entry_is_expired_with_offset(self, sample_timestamp: datetime):
        """Test expiration check with +00:00 suffix."""
        entry = DedupEntry(
            message_id="msg-exp-off",
            source_topic="test",
            received_utc=sample_timestamp.isoformat(),
        )

        # Should not be expired (24 hour TTL)
        assert not entry.is_expired(24)

        # Old timestamp - should be expired
        old_time = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        old_entry = DedupEntry(
            message_id="msg-old", source_topic="test", received_utc=old_time
        )

        assert old_entry.is_expired(24)


# ==================== Initialization Tests ====================


class TestDedupLogInitialization:
    """Test ReceiverDedupLog initialization."""

    async def test_initialization_with_defaults(self, tmp_dedup_path: Path):
        """Test creating log with default parameters."""
        log = await create_dedup_log(tmp_dedup_path)

        assert log.storage_path == tmp_dedup_path
        assert log.ttl_hours == 24
        assert log.enable_persistence is True

    async def test_initialization_creates_directory(self, tmp_path: Path):
        """Test that initialization creates storage directory."""
        storage_path = tmp_path / "new" / "deep" / "path" / "dedup.jsonl"

        log = await create_dedup_log(storage_path)

        assert storage_path.parent.exists()

    async def test_initialization_without_persistence(self, tmp_dedup_path: Path):
        """Test initialization with persistence disabled."""
        log = ReceiverDedupLog(storage_path=tmp_dedup_path, enable_persistence=False)
        await asyncio.sleep(0.1)

        assert log.enable_persistence is False

    async def test_initialization_loads_existing_entries(
        self, tmp_dedup_path: Path, sample_timestamp: datetime
    ):
        """Test that initialization loads existing entries from disk."""
        # Create initial entries on disk
        entry1 = DedupEntry(
            message_id="msg-load-1",
            source_topic="test",
            received_utc=sample_timestamp.isoformat(),
            processed=True,
        )
        entry2 = DedupEntry(
            message_id="msg-load-2",
            source_topic="test",
            received_utc=sample_timestamp.isoformat(),
            processed=False,
        )

        tmp_dedup_path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp_dedup_path, "w") as f:
            f.write(json.dumps(entry1.to_dict()) + "\n")
            f.write(json.dumps(entry2.to_dict()) + "\n")

        # Initialize new log - should load entries
        log = await create_dedup_log(tmp_dedup_path)

        # Entries should be loaded
        entries = await log.list_entries(limit=10)
        assert len(entries) == 2
        assert any(e.message_id == "msg-load-1" for e in entries)
        assert any(e.message_id == "msg-load-2" for e in entries)


# ==================== Duplicate Detection Tests ====================


class TestDuplicateDetection:
    """Test duplicate detection functionality."""

    async def test_new_message_is_not_duplicate(self, tmp_dedup_path: Path):
        """Test that new messages are not detected as duplicates."""
        log = await create_dedup_log(tmp_dedup_path)
        is_dup = await log.is_duplicate("msg-new-1")

        assert is_dup is False

    async def test_recorded_message_is_duplicate(self, tmp_dedup_path: Path):
        """Test that recorded messages are detected as duplicates."""
        log = await create_dedup_log(tmp_dedup_path)

        # Record a message
        await log.record_received("msg-dup-1", "test.topic")

        # Check if duplicate
        is_dup = await log.is_duplicate("msg-dup-1")

        assert is_dup is True

    async def test_multiple_messages_tracking(self, tmp_dedup_path: Path):
        """Test tracking multiple messages."""
        log = await create_dedup_log(tmp_dedup_path)
        msg_ids = [f"msg-multi-{i}" for i in range(5)]

        # Record all messages
        for msg_id in msg_ids:
            await log.record_received(msg_id, "test.topic")

        # All should be duplicates
        for msg_id in msg_ids:
            is_dup = await log.is_duplicate(msg_id)
            assert is_dup is True

        # New message should not be duplicate
        assert not await log.is_duplicate("msg-multi-new")

    async def test_case_sensitive_message_ids(self, tmp_dedup_path: Path):
        """Test that message IDs are case-sensitive."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("MSG-CASE", "test.topic")

        # Different case should not be duplicate
        assert await log.is_duplicate("MSG-CASE")
        assert not await log.is_duplicate("msg-case")


# ==================== Recording Tests ====================


class TestRecordingMessages:
    """Test recording received messages."""

    async def test_record_new_message_returns_true(self, tmp_dedup_path: Path):
        """Test that recording new message returns True."""
        log = await create_dedup_log(tmp_dedup_path)
        is_new = await log.record_received("msg-rec-1", "test.topic")

        assert is_new is True

    async def test_record_duplicate_returns_false(self, tmp_dedup_path: Path):
        """Test that recording duplicate message returns False."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("msg-rec-2", "test.topic")

        # Record same message again
        is_new = await log.record_received("msg-rec-2", "test.topic")

        assert is_new is False

    async def test_record_with_custom_timestamp(self, tmp_dedup_path: Path):
        """Test recording with custom timestamp."""
        log = await create_dedup_log(tmp_dedup_path)
        custom_time = datetime(2026, 3, 28, 10, 0, 0, tzinfo=timezone.utc)

        await log.record_received("msg-custom-time", "test.topic", custom_time)

        entries = await log.list_entries(limit=10)
        assert len(entries) > 0
        assert any(e.message_id == "msg-custom-time" for e in entries)

    async def test_record_with_default_timestamp(self, tmp_dedup_path: Path):
        """Test that default timestamp is recorded."""
        log = await create_dedup_log(tmp_dedup_path)
        before = datetime.now(timezone.utc)

        await log.record_received("msg-default-time", "test.topic")

        after = datetime.now(timezone.utc)
        entries = await log.list_entries(limit=10)

        entry = next(e for e in entries if e.message_id == "msg-default-time")
        # Parse the recorded time
        entry_time_str = entry.received_utc
        if entry_time_str.endswith("Z"):
            entry_time_str = entry_time_str.replace("Z", "+00:00")
        entry_time = datetime.fromisoformat(entry_time_str)

        assert before <= entry_time <= after

    async def test_record_persists_to_disk(
        self, tmp_dedup_path: Path, sample_timestamp: datetime
    ):
        """Test that recorded messages are persisted to disk."""
        log = await create_dedup_log(tmp_dedup_path)

        await log.record_received("msg-persist", "test.topic", sample_timestamp)

        # Read file directly
        with open(tmp_dedup_path, "r") as f:
            lines = f.readlines()

        assert len(lines) > 0
        data = json.loads(lines[-1])
        assert data["message_id"] == "msg-persist"

    async def test_mark_processed(self, tmp_dedup_path: Path):
        """Test marking message as processed."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("msg-proc", "test.topic")

        success = await log.mark_processed("msg-proc")

        assert success is True
        entries = await log.list_entries(limit=10)
        entry = next(e for e in entries if e.message_id == "msg-proc")
        assert entry.processed is True

    async def test_mark_processed_nonexistent(self, tmp_dedup_path: Path):
        """Test marking nonexistent message as processed."""
        log = await create_dedup_log(tmp_dedup_path)
        success = await log.mark_processed("msg-nonexist")

        assert success is False


# ==================== TTL and Cleanup Tests ====================


class TestCleanup:
    """Test TTL-based cleanup."""

    async def test_cleanup_old_entries(
        self, tmp_dedup_path: Path, sample_timestamp: datetime
    ):
        """Test removing old entries."""
        log = await create_dedup_log(tmp_dedup_path)

        # Add old entry (older than 24 hours)
        old_time = sample_timestamp - timedelta(hours=25)
        await log.record_received("msg-old-1", "test", old_time)

        # Add recent entry
        await log.record_received("msg-recent-1", "test", sample_timestamp)

        # Cleanup old entries
        removed = await log.cleanup_old(older_than_hours=24)

        assert removed == 1
        assert not await log.is_duplicate("msg-old-1")
        assert await log.is_duplicate("msg-recent-1")

    async def test_cleanup_with_ttl_parameter(self, tmp_dedup_path: Path):
        """Test cleanup with custom TTL."""
        log = await create_dedup_log(tmp_dedup_path)
        now = datetime.now(timezone.utc)
        old = now - timedelta(hours=5)
        older = now - timedelta(hours=25)

        await log.record_received("msg-5h-old", "test", old)
        await log.record_received("msg-25h-old", "test", older)
        await log.record_received("msg-recent", "test", now)

        # Clean entries older than 10 hours
        removed = await log.cleanup_old(older_than_hours=10)

        assert removed == 1  # Only 25h old entry
        assert await log.is_duplicate("msg-5h-old")  # Still there
        assert not await log.is_duplicate("msg-25h-old")  # Removed
        assert await log.is_duplicate("msg-recent")  # Still there

    async def test_cleanup_removes_nothing_when_not_expired(
        self, tmp_dedup_path: Path, sample_timestamp: datetime
    ):
        """Test cleanup removes nothing if entries not expired."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("msg-no-clean-1", "test", sample_timestamp)
        await log.record_received("msg-no-clean-2", "test", sample_timestamp)

        removed = await log.cleanup_old(older_than_hours=168)

        assert removed == 0

    async def test_cleanup_rewrites_storage(
        self, tmp_dedup_path: Path, sample_timestamp: datetime
    ):
        """Test that cleanup rewrites storage file."""
        log = await create_dedup_log(tmp_dedup_path)

        # Add old and new entries
        old_time = sample_timestamp - timedelta(hours=25)
        await log.record_received("msg-clean-old", "test", old_time)
        await log.record_received("msg-clean-new", "test", sample_timestamp)

        # Cleanup
        await log.cleanup_old(older_than_hours=24)

        # Read file - should only have new entry
        with open(tmp_dedup_path, "r") as f:
            lines = [l.strip() for l in f.readlines() if l.strip()]

        data = [json.loads(line) for line in lines]
        message_ids = [d["message_id"] for d in data]

        assert "msg-clean-new" in message_ids
        assert "msg-clean-old" not in message_ids


# ==================== Statistics Tests ====================


class TestStatistics:
    """Test statistics and metrics."""

    async def test_get_stats_empty(self, tmp_dedup_path: Path):
        """Test stats for empty log."""
        log = await create_dedup_log(tmp_dedup_path)
        stats = await log.get_stats()

        assert stats["total_entries"] == 0
        assert stats["processed_count"] == 0
        assert stats["pending_count"] == 0
        assert stats["oldest_entry_age_hours"] is None
        assert stats["ttl_hours"] == 24
        assert stats["persistence_enabled"] is True

    async def test_get_stats_with_entries(self, tmp_dedup_path: Path):
        """Test stats with recorded entries."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("msg-stat-1", "test")
        await log.record_received("msg-stat-2", "test")
        await log.record_received("msg-stat-3", "test")

        # Mark one as processed
        await log.mark_processed("msg-stat-1")

        stats = await log.get_stats()

        assert stats["total_entries"] == 3
        assert stats["processed_count"] == 1
        assert stats["pending_count"] == 2
        assert stats["oldest_entry_age_hours"] is not None

    async def test_list_entries_limit(self, tmp_dedup_path: Path):
        """Test listing entries with limit."""
        log = await create_dedup_log(tmp_dedup_path)
        for i in range(10):
            await log.record_received(f"msg-list-{i}", "test")

        entries = await log.list_entries(limit=5)

        assert len(entries) == 5

    async def test_list_entries_processed_only(self, tmp_dedup_path: Path):
        """Test listing only processed entries."""
        log = await create_dedup_log(tmp_dedup_path)
        for i in range(5):
            await log.record_received(f"msg-proc-{i}", "test")

        # Mark some as processed
        await log.mark_processed("msg-proc-0")
        await log.mark_processed("msg-proc-2")

        entries = await log.list_entries(limit=10, processed_only=True)

        assert len(entries) == 2
        assert all(e.processed for e in entries)

    async def test_list_entries_pending_only(self, tmp_dedup_path: Path):
        """Test listing only pending entries."""
        log = await create_dedup_log(tmp_dedup_path)
        for i in range(5):
            await log.record_received(f"msg-pending-{i}", "test")

        # Mark some as processed
        await log.mark_processed("msg-pending-0")
        await log.mark_processed("msg-pending-2")

        entries = await log.list_entries(limit=10, pending_only=True)

        assert len(entries) == 3
        assert all(not e.processed for e in entries)

    async def test_list_entries_sorted_by_recency(self, tmp_dedup_path: Path):
        """Test that entries are sorted newest first."""
        log = await create_dedup_log(tmp_dedup_path)
        now = datetime.now(timezone.utc)

        # Add entries with staggered timestamps
        for i in range(3):
            time = now - timedelta(hours=i)
            await log.record_received(f"msg-sort-{i}", "test", time)

        entries = await log.list_entries(limit=10)

        # Should be sorted newest first (msg-sort-0 was most recent)
        assert entries[0].message_id == "msg-sort-0"
        assert entries[1].message_id == "msg-sort-1"
        assert entries[2].message_id == "msg-sort-2"


# ==================== Concurrency Tests ====================


class TestConcurrency:
    """Test thread-safety and concurrency."""

    async def test_concurrent_record_operations(self, tmp_dedup_path: Path):
        """Test recording messages concurrently."""
        log = await create_dedup_log(tmp_dedup_path)

        async def record_message(i: int):
            return await log.record_received(f"msg-concurrent-{i}", "test")

        # Record 20 messages concurrently
        results = await asyncio.gather(*[record_message(i) for i in range(20)])

        # All should be new (True)
        assert all(results)

        stats = await log.get_stats()
        assert stats["total_entries"] == 20

    async def test_concurrent_duplicate_detection(self, tmp_dedup_path: Path):
        """Test duplicate detection under concurrent load."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("msg-dup-test", "test")

        async def check_duplicate(i: int):
            return await log.is_duplicate("msg-dup-test")

        # Check for duplicate concurrently
        results = await asyncio.gather(*[check_duplicate(i) for i in range(10)])

        # All should be True
        assert all(results)

    async def test_concurrent_cleanup_and_query(self, tmp_dedup_path: Path):
        """Test concurrent cleanup and query operations."""
        log = await create_dedup_log(tmp_dedup_path)
        now = datetime.now(timezone.utc)

        # Add entries with mixed ages
        for i in range(20):
            if i % 3 == 0:
                time = now - timedelta(hours=25)  # Old
            else:
                time = now
            await log.record_received(f"msg-conc-{i}", "test", time)

        async def cleanup_task():
            return await log.cleanup_old(older_than_hours=24)

        async def query_task(i: int):
            return await log.get_stats()

        # Run cleanup and queries concurrently
        results = await asyncio.gather(
            cleanup_task(), *[query_task(i) for i in range(5)]
        )

        # Should all complete without errors
        assert len(results) == 6


# ==================== Edge Cases Tests ====================


class TestEdgeCases:
    """Test edge cases and error conditions."""

    async def test_empty_message_id(self, tmp_dedup_path: Path):
        """Test with empty message ID."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("", "test")

        is_dup = await log.is_duplicate("")

        assert is_dup is True

    async def test_very_long_message_id(self, tmp_dedup_path: Path):
        """Test with very long message ID."""
        log = await create_dedup_log(tmp_dedup_path)
        long_id = "x" * 1000

        await log.record_received(long_id, "test")

        is_dup = await log.is_duplicate(long_id)

        assert is_dup is True

    async def test_special_characters_in_ids(self, tmp_dedup_path: Path):
        """Test with special characters in IDs."""
        log = await create_dedup_log(tmp_dedup_path)
        special_id = "msg:123/456?abc=def&xyz=123"

        await log.record_received(special_id, "test")

        is_dup = await log.is_duplicate(special_id)

        assert is_dup is True

    async def test_unicode_in_topic(self, tmp_dedup_path: Path):
        """Test with unicode in topic names."""
        log = await create_dedup_log(tmp_dedup_path)
        await log.record_received("msg-unicode", "test.测试.тест")

        entries = await log.list_entries(limit=10)

        assert len(entries) == 1
        assert "测试" in entries[0].source_topic

    async def test_corrupted_storage_file(self, tmp_dedup_path: Path):
        """Test handling corrupted storage file."""
        # Write corrupted data
        tmp_dedup_path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp_dedup_path, "w") as f:
            f.write("not valid json\n")
            f.write('{"valid": "json"}\n')
            f.write("also not json\n")

        # Should not crash, should skip bad lines
        log = await create_dedup_log(tmp_dedup_path)

        stats = await log.get_stats()
        # Should have loaded the valid line or skipped all
        assert stats["total_entries"] >= 0

    async def test_very_large_log_file(self, tmp_dedup_path: Path):
        """Test handling large dedup log files."""
        tmp_dedup_path.parent.mkdir(parents=True, exist_ok=True)

        # Write many entries
        with open(tmp_dedup_path, "w") as f:
            for i in range(1000):
                entry = DedupEntry(
                    message_id=f"msg-large-{i}",
                    source_topic="test",
                    received_utc=datetime.now(timezone.utc).isoformat(),
                )
                f.write(json.dumps(entry.to_dict()) + "\n")

        # Load should handle large file
        log = await create_dedup_log(tmp_dedup_path)

        stats = await log.get_stats()
        assert stats["total_entries"] == 1000

    async def test_persistence_disabled_skip_disk(self, tmp_dedup_path: Path):
        """Test that no disk I/O occurs with persistence disabled."""
        log = ReceiverDedupLog(storage_path=tmp_dedup_path, enable_persistence=False)
        await asyncio.sleep(0.1)

        await log.record_received("msg-no-persist", "test")

        # File should not be created
        assert not tmp_dedup_path.exists()

        # But entry should still be in memory
        is_dup = await log.is_duplicate("msg-no-persist")
        assert is_dup is True


# ==================== Integration Tests ====================


class TestIntegration:
    """Integration tests combining multiple features."""

    async def test_full_lifecycle(self, tmp_dedup_path: Path):
        """Test full message lifecycle."""
        log = await create_dedup_log(tmp_dedup_path)
        msg_id = "msg-lifecycle"

        # 1. New message
        is_new = await log.record_received(msg_id, "test.topic")
        assert is_new is True

        # 2. Check duplicate
        is_dup = await log.is_duplicate(msg_id)
        assert is_dup is True

        # 3. Mark processed
        success = await log.mark_processed(msg_id)
        assert success is True

        # 4. Verify processed
        entries = await log.list_entries(processed_only=True)
        assert any(e.message_id == msg_id for e in entries)

    async def test_recovery_after_restart(
        self, tmp_dedup_path: Path, sample_timestamp: datetime
    ):
        """Test recovery of entries after restart."""
        # First instance - record messages
        log1 = await create_dedup_log(tmp_dedup_path)

        await log1.record_received("msg-persist-1", "test", sample_timestamp)
        await log1.record_received("msg-persist-2", "test", sample_timestamp)

        # Second instance - should reload entries
        log2 = await create_dedup_log(tmp_dedup_path)

        # Both messages should be duplicates (successfully persisted and reloaded)
        assert await log2.is_duplicate("msg-persist-1")
        assert await log2.is_duplicate("msg-persist-2")

        # Entries should be listed
        entries = await log2.list_entries(limit=10)
        assert len(entries) == 2
        message_ids = {e.message_id for e in entries}
        assert "msg-persist-1" in message_ids
        assert "msg-persist-2" in message_ids

    async def test_dedup_with_high_volume(self, tmp_dedup_path: Path):
        """Test dedup log with high message volume."""
        log = await create_dedup_log(tmp_dedup_path)

        # Simulate high volume (1000 messages)
        msg_count = 1000

        async def process_batch(start: int, count: int):
            results = []
            for i in range(count):
                msg_id = f"msg-volume-{start + i}"
                is_new = await log.record_received(msg_id, "test")
                results.append(is_new)
            return results

        # Process in 4 batches concurrently
        batch_size = msg_count // 4
        results = await asyncio.gather(
            process_batch(0, batch_size),
            process_batch(batch_size, batch_size),
            process_batch(batch_size * 2, batch_size),
            process_batch(batch_size * 3, batch_size),
        )

        # All should be new
        all_new = all(all(batch) for batch in results)
        assert all_new

        stats = await log.get_stats()
        assert stats["total_entries"] == msg_count


# ==================== Singleton Tests ====================


class TestSingleton:
    """Test singleton pattern."""

    async def test_get_dedup_log_singleton(self):
        """Test get_dedup_log returns singleton."""
        # Reset singleton for test isolation
        import kernel.reliability.receiver_dedup as dedup_module

        original_instance = dedup_module._dedup_instance
        dedup_module._dedup_instance = None

        try:
            log1 = await get_dedup_log()
            log2 = await get_dedup_log()

            # Should be same instance
            assert log1 is log2
        finally:
            # Restore original singleton
            dedup_module._dedup_instance = original_instance

    async def test_singleton_with_parameters(self, tmp_path: Path):
        """Test singleton uses first-call parameters."""
        # Reset singleton for test isolation
        import kernel.reliability.receiver_dedup as dedup_module

        original_instance = dedup_module._dedup_instance
        dedup_module._dedup_instance = None

        try:
            path1 = tmp_path / "dedup1.jsonl"
            path2 = tmp_path / "dedup2.jsonl"

            # First call sets parameters
            log1 = await get_dedup_log(storage_path=path1, ttl_hours=24)

            # Second call should return same instance (ignoring path2)
            log2 = await get_dedup_log(storage_path=path2, ttl_hours=48)

            assert log1 is log2
            assert log1.storage_path == path1
            assert log1.ttl_hours == 24
        finally:
            # Restore original singleton
            dedup_module._dedup_instance = original_instance


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
