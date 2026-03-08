"""
Test Suite for DurableSubjectManager (Phase 3.2)

Tests stream creation, deletion, status tracking, and reconfiguration.
Uses mock JetStream connection for isolation.
"""

import pytest
import asyncio
from datetime import datetime, timedelta

from kernel.reliability.jetstream import (
    DurableSubjectManager,
    RetentionPolicy,
    StreamStatus,
    create_durable_subject_manager,
)
from kernel.reliability.jetstream.subject_manager import (
    MockStreamConnection,
    RetentionPolicyType,
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def event_loop():
    """Provide event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def manager():
    """Create a DurableSubjectManager with mock connection."""
    return DurableSubjectManager(
        connection=MockStreamConnection(),
        default_replication_factor=3,
    )


@pytest.fixture
def basic_subject():
    """Standard subject name for testing."""
    return "operations.guild.scheduler"


@pytest.fixture
def time_retention():
    """Time-based retention policy."""
    return RetentionPolicy(
        policy_type=RetentionPolicyType.TIME,
        max_age_hours=24,
    )


# ============================================================================
# Test: Stream Creation
# ============================================================================

@pytest.mark.asyncio
async def test_create_stream_basic(manager, basic_subject):
    """Test basic stream creation with defaults."""
    status = await manager.create_stream(basic_subject)
    
    assert status.subject == basic_subject
    assert status.state == "healthy"
    assert status.message_count == 0
    assert status.byte_count == 0
    assert status.replication_factor == 3
    assert len(status.replicas) == 3
    assert status.healthy is True


@pytest.mark.asyncio
async def test_create_stream_with_custom_replication(manager, basic_subject):
    """Test stream creation with custom replication factor."""
    status = await manager.create_stream(
        basic_subject,
        replication_factor=5,
    )
    
    assert status.replication_factor == 5
    assert len(status.replicas) == 5


@pytest.mark.asyncio
async def test_create_stream_with_retention_policy(manager, basic_subject, time_retention):
    """Test stream creation with custom retention policy."""
    status = await manager.create_stream(
        basic_subject,
        retention_policy=time_retention,
    )
    
    assert status.retention_policy == time_retention
    assert status.retention_policy.max_age_hours == 24


@pytest.mark.asyncio
async def test_create_stream_invalid_subject(manager):
    """Test that invalid subjects are rejected."""
    with pytest.raises(ValueError, match="Invalid subject"):
        await manager.create_stream("")
    
    with pytest.raises(ValueError, match="Invalid subject"):
        await manager.create_stream(None)


@pytest.mark.asyncio
async def test_create_stream_duplicate(manager, basic_subject):
    """Test that duplicate stream creation is rejected."""
    await manager.create_stream(basic_subject)
    
    with pytest.raises(ValueError, match="already exists"):
        await manager.create_stream(basic_subject)


@pytest.mark.asyncio
async def test_create_stream_replication_bounds(manager):
    """Test that replication factor is bounded (1-5)."""
    # Should clamp to max 5
    status = await manager.create_stream("subject.1", replication_factor=10)
    assert status.replication_factor == 5
    
    # Should clamp to min 1 (negative becomes 1)
    status = await manager.create_stream("subject.2", replication_factor=-1)
    assert status.replication_factor == 1


# ============================================================================
# Test: Stream Deletion
# ============================================================================

@pytest.mark.asyncio
async def test_delete_stream(manager, basic_subject):
    """Test stream deletion."""
    await manager.create_stream(basic_subject)
    
    # Should exist
    assert await manager.stream_exists(basic_subject) is True
    
    # Delete
    await manager.delete_stream(basic_subject)
    
    # Should not exist
    assert await manager.stream_exists(basic_subject) is False


@pytest.mark.asyncio
async def test_delete_nonexistent_stream(manager):
    """Test that deleting non-existent stream raises error."""
    with pytest.raises(ValueError, match="does not exist"):
        await manager.delete_stream("nonexistent.subject")


@pytest.mark.asyncio
async def test_delete_records_history(manager, basic_subject):
    """Test that deletions are recorded in history."""
    await manager.create_stream(basic_subject)
    await manager.delete_stream(basic_subject)
    
    assert len(manager._deletion_history) == 1
    assert manager._deletion_history[0]["subject"] == basic_subject


# ============================================================================
# Test: Stream Status Queries
# ============================================================================

@pytest.mark.asyncio
async def test_get_stream(manager, basic_subject):
    """Test retrieving stream status."""
    created = await manager.create_stream(basic_subject)
    retrieved = await manager.get_stream(basic_subject)
    
    assert retrieved.subject == created.subject
    assert retrieved.state == created.state
    assert retrieved.replication_factor == created.replication_factor


@pytest.mark.asyncio
async def test_get_stream_status_alias(manager, basic_subject):
    """Test that get_stream_status is alias for get_stream."""
    created = await manager.create_stream(basic_subject)
    status = await manager.get_stream_status(basic_subject)
    
    assert status.subject == basic_subject


@pytest.mark.asyncio
async def test_get_nonexistent_stream(manager):
    """Test that querying non-existent stream raises error."""
    with pytest.raises(ValueError, match="does not exist"):
        await manager.get_stream("nonexistent.subject")


@pytest.mark.asyncio
async def test_stream_exists(manager, basic_subject):
    """Test stream existence checking."""
    assert await manager.stream_exists(basic_subject) is False
    
    await manager.create_stream(basic_subject)
    assert await manager.stream_exists(basic_subject) is True
    
    await manager.delete_stream(basic_subject)
    assert await manager.stream_exists(basic_subject) is False


@pytest.mark.asyncio
async def test_list_streams(manager):
    """Test listing all streams."""
    subjects = ["operations.guild", "operations.scheduler", "operations.sync"]
    
    for subject in subjects:
        await manager.create_stream(subject)
    
    streams = await manager.list_streams()
    
    assert len(streams) == 3
    assert {s.subject for s in streams} == set(subjects)


@pytest.mark.asyncio
async def test_list_streams_empty(manager):
    """Test listing streams when empty."""
    streams = await manager.list_streams()
    assert len(streams) == 0


# ============================================================================
# Test: Stream Reconfiguration
# ============================================================================

@pytest.mark.asyncio
async def test_reconfigure_replication(manager, basic_subject):
    """Test changing replication factor."""
    await manager.create_stream(basic_subject, replication_factor=2)
    
    status = await manager.reconfigure_replication(basic_subject, 4)
    
    assert status.replication_factor == 4
    assert len(status.replicas) == 4


@pytest.mark.asyncio
async def test_reconfigure_nonexistent_stream(manager):
    """Test that reconfiguring non-existent stream raises error."""
    with pytest.raises(ValueError, match="does not exist"):
        await manager.reconfigure_replication("nonexistent.subject", 5)


@pytest.mark.asyncio
async def test_reconfigure_replication_bounds(manager, basic_subject):
    """Test that replication bounds are enforced on reconfigure."""
    await manager.create_stream(basic_subject)
    
    # Should clamp to max 5
    status = await manager.reconfigure_replication(basic_subject, 10)
    assert status.replication_factor == 5
    
    # Should clamp to min 1
    status = await manager.reconfigure_replication(basic_subject, -1)
    assert status.replication_factor == 1


@pytest.mark.asyncio
async def test_update_retention(manager, basic_subject, time_retention):
    """Test updating retention policy."""
    await manager.create_stream(basic_subject)
    
    status = await manager.update_retention(basic_subject, time_retention)
    
    assert status.retention_policy == time_retention
    assert status.retention_policy.max_age_hours == 24


@pytest.mark.asyncio
async def test_update_retention_nonexistent(manager):
    """Test that updating non-existent stream raises error."""
    policy = RetentionPolicy(policy_type=RetentionPolicyType.TIME, max_age_hours=24)
    
    with pytest.raises(ValueError, match="does not exist"):
        await manager.update_retention("nonexistent.subject", policy)


# ============================================================================
# Test: Health Monitoring
# ============================================================================

@pytest.mark.asyncio
async def test_get_health_status_empty(manager):
    """Test health status when no streams."""
    health = await manager.get_health_status()
    
    assert health["total_streams"] == 0
    assert health["healthy_streams"] == 0
    assert health["degraded_streams"] == 0
    assert health["connected"] is True


@pytest.mark.asyncio
async def test_get_health_status_with_streams(manager):
    """Test health status with active streams."""
    await manager.create_stream("subject.1")
    await manager.create_stream("subject.2")
    await manager.create_stream("subject.3")
    
    health = await manager.get_health_status()
    
    assert health["total_streams"] == 3
    assert health["healthy_streams"] == 3
    assert health["degraded_streams"] == 0


@pytest.mark.asyncio
async def test_stream_is_healthy(manager, basic_subject):
    """Test stream health check method."""
    status = await manager.create_stream(basic_subject)
    
    assert status.is_healthy() is True
    assert status.state == "healthy"


@pytest.mark.asyncio
async def test_stream_replica_status(manager, basic_subject):
    """Test replica status tracking."""
    status = await manager.create_stream(basic_subject, replication_factor=3)
    
    replicas = status.replica_status()
    
    assert len(replicas) == 3
    assert all(replicas.values())  # All should be True


# ============================================================================
# Test: Connection Errors
# ============================================================================

@pytest.mark.asyncio
async def test_create_stream_disconnected():
    """Test that create fails when disconnected."""
    connection = MockStreamConnection(should_fail=True)
    manager = DurableSubjectManager(connection=connection)
    
    with pytest.raises(ConnectionError, match="Not connected"):
        await manager.create_stream("subject.test")


@pytest.mark.asyncio
async def test_factory_connection_error():
    """Test factory function with connection error."""
    connection = MockStreamConnection(should_fail=True)
    
    with pytest.raises(ConnectionError, match="Cannot connect"):
        await create_durable_subject_manager(connection=connection)


# ============================================================================
# Test: Timestamp and Metadata
# ============================================================================

@pytest.mark.asyncio
async def test_stream_creation_timestamp(manager, basic_subject):
    """Test that creation timestamp is recorded."""
    before = datetime.utcnow().replace(tzinfo=None)
    status = await manager.create_stream(basic_subject)
    after = datetime.utcnow().replace(tzinfo=None)
    
    created_time = datetime.fromisoformat(
        status.last_updated_utc.replace("Z", "")
    )
    
    assert before <= created_time <= after


@pytest.mark.asyncio
async def test_creation_history(manager):
    """Test that creation history is tracked."""
    subjects = ["subject.1", "subject.2", "subject.3"]
    
    for subject in subjects:
        await manager.create_stream(subject, replication_factor=2)
    
    assert len(manager._creation_history) == 3
    assert {h["subject"] for h in manager._creation_history} == set(subjects)
    assert all(h["replication_factor"] == 2 for h in manager._creation_history)


# ============================================================================
# Test: Retention Policy Validation
# ============================================================================

@pytest.mark.asyncio
async def test_retention_policy_invalid_time():
    """Test that TIME policy requires max_age_hours."""
    with pytest.raises(ValueError, match="requires max_age_hours"):
        RetentionPolicy(policy_type=RetentionPolicyType.TIME, max_age_hours=None)


@pytest.mark.asyncio
async def test_retention_policy_invalid_limits():
    """Test that LIMITS policy requires at least one limit."""
    with pytest.raises(ValueError, match="requires at least one limit"):
        RetentionPolicy(
            policy_type=RetentionPolicyType.LIMITS,
            max_bytes=None,
            max_messages=None,
            max_age_hours=None,
        )


@pytest.mark.asyncio
async def test_retention_policy_valid_limits():
    """Test valid LIMITS retention policies."""
    # Size-based
    policy1 = RetentionPolicy(
        policy_type=RetentionPolicyType.LIMITS,
        max_bytes=1000000,
    )
    assert policy1.max_bytes == 1000000
    
    # Count-based
    policy2 = RetentionPolicy(
        policy_type=RetentionPolicyType.LIMITS,
        max_messages=10000,
    )
    assert policy2.max_messages == 10000


# ============================================================================
# Test: Concurrency and Locking
# ============================================================================

@pytest.mark.asyncio
async def test_concurrent_stream_creation(manager):
    """Test that concurrent operations are safe."""
    subjects = [f"subject.{i}" for i in range(10)]
    
    # Create all simultaneously
    tasks = [manager.create_stream(subject) for subject in subjects]
    results = await asyncio.gather(*tasks)
    
    assert len(results) == 10
    assert all(r.healthy for r in results)
    
    # Verify all exist
    streams = await manager.list_streams()
    assert len(streams) == 10


@pytest.mark.asyncio
async def test_concurrent_mixed_operations(manager):
    """Test concurrent create/query/delete operations."""
    # Create initial streams
    subject1 = "subject.1"
    subject2 = "subject.2"
    
    await manager.create_stream(subject1)
    await manager.create_stream(subject2)
    
    # Concurrent operations
    tasks = [
        manager.get_stream(subject1),
        manager.reconfigure_replication(subject1, 4),
        manager.stream_exists(subject2),
        manager.list_streams(),
    ]
    
    results = await asyncio.gather(*tasks)
    
    assert len(results) == 4
    assert results[0].subject == subject1  # get_stream
    assert results[1].replication_factor == 4  # reconfigure
    assert results[2] is True  # exists
    assert len(results[3]) == 2  # list_streams


# ============================================================================
# Test: Cleanup
# ============================================================================

@pytest.mark.asyncio
async def test_cleanup(manager, basic_subject):
    """Test resource cleanup."""
    await manager.create_stream(basic_subject)
    
    # Should not raise
    await manager.cleanup()
