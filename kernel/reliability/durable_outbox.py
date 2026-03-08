"""
Durable Outbox for Hive Reliability Runtime (Phase 3.0)

Provides write-before-send durability for all outbound messages.
Enables safe restart and replay of unacked messages.

Usage:
    outbox = DurableOutbox(root_dir="/path/to/hive/data")
    
    # Write message to durable log before sending
    entry = await outbox.write_message(
        message=envelope,
        target_topic="operations.guild.scheduler",
        require_ack=True
    )
    
    # Send the message (outside this module)
    await transport.send(entry.envelope, topic=entry.target_topic)
    
    # Mark as sent after successful transmission
    await outbox.mark_sent(entry.entry_id, transport="nats")
    
    # Mark as acked when receiver confirms
    await outbox.mark_acked(entry.message_id)
    
    # On restart, replay all pending
    pending = await outbox.list_pending()
    for entry in pending:
        await replay_engine.replay(entry)
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import asyncio
import time
import logging

logger = logging.getLogger(__name__)


class OutboxStatus(str, Enum):
    """Status of an outbox entry."""
    PENDING = "pending"
    SENT = "sent"
    ACKED = "acked"
    FAILED = "failed"
    EXPIRED = "expired"


class OutboxTransport(str, Enum):
    """Transport method used for delivery."""
    NATS = "nats"
    FILE = "file"
    MEMORY = "memory"
    HTTP = "http"


@dataclass
class OutboxEntry:
    """Single entry in the durable outbox."""
    entry_id: str
    message_id: str
    target_topic: str
    envelope: dict
    status: str = OutboxStatus.PENDING.value
    require_ack: bool = False
    created_utc: str = None
    sent_utc: Optional[str] = None
    acked_utc: Optional[str] = None
    delivery_attempts: int = 0
    last_error: Optional[str] = None
    transport: str = OutboxTransport.NATS.value
    ttl_seconds: int = 2592000  # 30 days default
    # Phase 3.2 JetStream integration fields
    jetstream_sequence: Optional[int] = None
    jetstream_stream: Optional[str] = None
    jetstream_published: bool = False
    
    def __post_init__(self):
        """Initialize timestamps if not provided."""
        if self.created_utc is None:
            self.created_utc = datetime.utcnow().isoformat() + "Z"
    
    @classmethod
    def from_dict(cls, data: dict) -> "OutboxEntry":
        """Create from dictionary."""
        return cls(**data)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)
    
    def is_pending(self) -> bool:
        """Check if message is still pending delivery."""
        return self.status == OutboxStatus.PENDING.value
    
    def is_expired(self) -> bool:
        """Check if message has exceeded TTL."""
        created = datetime.fromisoformat(self.created_utc.replace('Z', '+00:00'))
        ttl_delta = timedelta(seconds=self.ttl_seconds)
        now = datetime.now(created.tzinfo) if created.tzinfo else datetime.utcnow()
        return now > (created + ttl_delta)


class DurableOutbox:
    """
    Hive-local durable message store for guaranteed delivery.
    
    Stores all outbound messages before transmission, tracks delivery state,
    and enables replay on restart.
    
    Phase 3.2 Enhancement: Optional JetStream replication for cluster-wide durability.
    When jetstream_publisher is provided, messages are replicated to JetStream cluster
    after local disk write (hybrid durability model).
    
    Storage: File-based (JSON lines) with optional upgrade to SQLite.
    Concurrency: Thread-safe via asyncio lock.
    """
    
    def __init__(self, root_dir: str = None, jetstream_publisher=None):
        """
        Initialize durable outbox.
        
        Args:
            root_dir: Root directory for outbox data.
                     Defaults to current working directory.
            jetstream_publisher: Optional JetStreamPublisher for cluster replication.
                                If provided, enables Phase 3.2 hybrid durability.
        """
        if root_dir is None:
            root_dir = os.getcwd()
        
        self.root_dir = Path(root_dir)
        self.outbox_dir = self.root_dir / "outbox"
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        
        # Main outbox log (append-only)
        self.outbox_log = self.outbox_dir / "outbox.jsonl"
        
        # Index for fast lookups: entry_id -> file offset
        self.index_file = self.outbox_dir / "outbox.index.json"
        
        # In-memory cache of all entries
        self._entries: dict[str, OutboxEntry] = {}
        self._lock = asyncio.Lock()
        
        # Phase 3.2: Optional JetStream integration
        self._jetstream_publisher = jetstream_publisher
        self._jetstream_enabled = jetstream_publisher is not None
        
        # Phase 3.3: Metrics integration
        try:
            from kernel.reliability.metrics import get_collector
            self._metrics = get_collector()
        except ImportError:
            self._metrics = None
        
        # Note: Call _load_entries() explicitly after construction
        # (removed auto-load to avoid event loop issues in __init__)
    
    async def _load_entries(self) -> None:
        """Load all existing entries from disk on startup."""
        if not self.outbox_log.exists():
            return
        
        async with self._lock:
            with open(self.outbox_log, 'r') as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        data = json.loads(line.strip())
                        entry = OutboxEntry.from_dict(data)
                        self._entries[entry.entry_id] = entry
                    except Exception as e:
                        print(f"Warning: Failed to load outbox entry: {e}")
    
    async def write_message(
        self,
        message: dict,
        target_topic: str,
        require_ack: bool = False,
        ttl_seconds: int = 2592000
    ) -> OutboxEntry:
        """
        Write message to durable outbox before transmission.
        
        Phase 3.0: Write to local disk first (synchronous durability)
        Phase 3.2: Optionally replicate to JetStream cluster (async replication)
        Phase 3.3: Collect metrics on writes and latency
        
        Args:
            message: Operation envelope dict to store
            target_topic: NATS topic or transport destination
            require_ack: Whether this message requires ACK
            ttl_seconds: Time-to-live before auto-expiry
        
        Returns:
            OutboxEntry with entry_id for tracking
        
        Raises:
            ValueError: If message format invalid
            IOError: If write to disk fails
        """
        write_start_time = time.time()
        
        # Validate required fields
        if not isinstance(message, dict):
            raise ValueError("message must be a dict")
        if "message_id" not in message:
            raise ValueError("message must contain message_id")
        if not target_topic:
            raise ValueError("target_topic required")
        
        # Create entry
        entry = OutboxEntry(
            entry_id=str(uuid.uuid4()),
            message_id=message.get("message_id"),
            target_topic=target_topic,
            envelope=message,
            require_ack=require_ack,
            ttl_seconds=ttl_seconds,
            created_utc=datetime.utcnow().isoformat() + "Z"
        )
        
        try:
            async with self._lock:
                # Phase 3.0: Write to local disk first (MUST be synchronous)
                with open(self.outbox_log, 'a') as f:
                    f.write(json.dumps(entry.to_dict()) + '\n')
                
                # Store in memory
                self._entries[entry.entry_id] = entry
            
            # Phase 3.2: Replicate to JetStream asynchronously
            if self._jetstream_enabled:
                try:
                    ack = await self._jetstream_publisher.publish_with_confirmation(
                        subject=target_topic,
                        envelope=message,
                        timeout_seconds=5.0,
                    )
                    # Update entry with JetStream metadata
                    entry.jetstream_sequence = ack.sequence
                    entry.jetstream_stream = ack.stream
                    entry.jetstream_published = True
                    await self._append_entry(entry)
                except Exception as e:
                    # Fallback: DurableOutbox will handle on restart
                    # Log warning but don't fail the write
                    logger.warning(f"JetStream publish failed for {entry.entry_id}: {e}")
                    entry.last_error = str(e)
                    await self._append_entry(entry)
            
            # Phase 3.3: Record metrics
            write_latency = time.time() - write_start_time
            if self._metrics:
                self._metrics.record_outbox_write("success", write_latency)
                # Update size metrics asynchronously
                asyncio.create_task(self._update_outbox_metrics())
            
            return entry
        
        except Exception as e:
            # Phase 3.3: Record failure metric
            write_latency = time.time() - write_start_time
            if self._metrics:
                self._metrics.record_outbox_write("error", write_latency)
                error_type = type(e).__name__.lower()
                self._metrics.record_outbox_error(error_type)
            raise
    
    async def _update_outbox_metrics(self) -> None:
        """Update outbox size and message count metrics"""
        if not self._metrics or not self.outbox_log.exists():
            return
        
        try:
            # Get current file size
            size_bytes = self.outbox_log.stat().st_size
            message_count = len(self._entries)
            self._metrics.set_outbox_size(size_bytes, message_count)
        except Exception as e:
            logger.debug(f"Failed to update outbox metrics: {e}")
    
    async def mark_sent(self, entry_id: str, transport: str = "nats") -> None:
        """
        Record that message was successfully sent.
        
        Args:
            entry_id: Entry ID to mark as sent
            transport: Transport used (nats, file, http, etc.)
        
        Raises:
            KeyError: If entry_id not found
        """
        async with self._lock:
            if entry_id not in self._entries:
                raise KeyError(f"Entry {entry_id} not found")
            
            entry = self._entries[entry_id]
            entry.status = OutboxStatus.SENT.value
            entry.sent_utc = datetime.utcnow().isoformat() + "Z"
            entry.transport = transport
            entry.delivery_attempts += 1
            
            # Write updated entry
            await self._append_entry(entry)
    
    async def mark_acked(self, message_id: str) -> None:
        """
        Record that message was acknowledged by receiver.
        
        Args:
            message_id: Message ID that was acked
        
        Returns:
            True if entry found and marked, False otherwise
        """
        async with self._lock:
            # Find entry by message_id
            for entry_id, entry in self._entries.items():
                if entry.message_id == message_id:
                    entry.status = OutboxStatus.ACKED.value
                    entry.acked_utc = datetime.utcnow().isoformat() + "Z"
                    await self._append_entry(entry)
                    return
    
    async def list_pending(self) -> List[OutboxEntry]:
        """
        Get all pending (non-acked) messages for replay.
        
        Returns:
            List of OutboxEntry objects with status=pending or sent
        """
        async with self._lock:
            return [
                entry for entry in self._entries.values()
                if entry.status in [OutboxStatus.PENDING.value, OutboxStatus.SENT.value]
                and not entry.is_expired()
            ]
    
    async def cleanup_acked(self, before_utc: datetime = None) -> int:
        """
        Remove acked messages older than cutoff.
        
        Args:
            before_utc: Delete acked messages before this time.
                       Defaults to 7 days ago.
        
        Returns:
            Count of entries deleted
        """
        if before_utc is None:
            before_utc = datetime.utcnow() - timedelta(days=7)
        
        # Ensure timezone consistency
        if before_utc.tzinfo is None:
            # If before_utc is naive, we compare with naive datetimes
            pass
        
        async with self._lock:
            to_delete = []
            for entry_id, entry in self._entries.items():
                if entry.status == OutboxStatus.ACKED.value:
                    if entry.acked_utc:
                        acked_time = datetime.fromisoformat(
                            entry.acked_utc.replace('Z', '+00:00')
                        )
                        # Make acked_time naive if before_utc is naive
                        if before_utc.tzinfo is None and acked_time.tzinfo is not None:
                            acked_time = acked_time.replace(tzinfo=None)
                        if acked_time < before_utc:
                            to_delete.append(entry_id)
            
            # Remove from memory
            for entry_id in to_delete:
                del self._entries[entry_id]
            
            # Rewrite log without deleted entries
            await self._rewrite_log()
            
            return len(to_delete)
    
    async def cleanup_expired(self) -> int:
        """
        Remove expired entries (exceeded TTL).
        
        Returns:
            Count of entries deleted
        """
        async with self._lock:
            to_delete = [
                entry_id for entry_id, entry in self._entries.items()
                if entry.is_expired()
            ]
            
            for entry_id in to_delete:
                del self._entries[entry_id]
            
            if to_delete:
                await self._rewrite_log()
            
            return len(to_delete)
    
    async def get_entry(self, entry_id: str) -> Optional[OutboxEntry]:
        """
        Retrieve a single entry by ID.
        
        Args:
            entry_id: Entry ID to retrieve
        
        Returns:
            OutboxEntry or None if not found
        """
        async with self._lock:
            return self._entries.get(entry_id)
    
    async def get_by_message_id(self, message_id: str) -> Optional[OutboxEntry]:
        """
        Find entry by original message_id.
        
        Args:
            message_id: Message ID to search for
        
        Returns:
            OutboxEntry or None if not found
        """
        async with self._lock:
            for entry in self._entries.values():
                if entry.message_id == message_id:
                    return entry
            return None
    
    async def count_by_status(self) -> dict[str, int]:
        """
        Get count of entries by status.
        
        Returns:
            Dict mapping status to count
        """
        async with self._lock:
            counts = {}
            for status in OutboxStatus:
                counts[status.value] = 0
            
            for entry in self._entries.values():
                counts[entry.status] = counts.get(entry.status, 0) + 1
            
            return counts
    
    async def _append_entry(self, entry: OutboxEntry) -> None:
        """Append updated entry to log (internal)."""
        with open(self.outbox_log, 'a') as f:
            f.write(json.dumps(entry.to_dict()) + '\n')
    
    async def _rewrite_log(self) -> None:
        """Rewrite log file with only current entries (internal)."""
        with open(self.outbox_log, 'w') as f:
            for entry in self._entries.values():
                f.write(json.dumps(entry.to_dict()) + '\n')
    
    async def health_check(self) -> dict[str, Any]:
        """
        Get health status of outbox.
        
        Returns:
            Dict with health metrics
        """
        counts = await self.count_by_status()
        return {
            "status": "healthy" if counts[OutboxStatus.FAILED.value] == 0 else "degraded",
            "total_entries": len(self._entries),
            "counts": counts,
            "outbox_size_mb": self.outbox_log.stat().st_size / (1024 * 1024) if self.outbox_log.exists() else 0,
            "jetstream_enabled": self._jetstream_enabled,
        }
    
    async def on_startup_recover(self) -> dict[str, int]:
        """
        Phase 3.2: Unified restart recovery with JetStream.
        
        On Hive startup, this method:
        1. Loads all pending entries from local disk (Phase 3.0)
        2. Checks if already replicated to JetStream (Phase 3.2)
        3. Re-publishes to JetStream if needed
        
        Returns:
            Dict with recovery statistics
        """
        stats = {
            "total_pending": 0,
            "jetstream_already_replicated": 0,
            "jetstream_republished": 0,
            "jetstream_failed": 0,
            "local_only": 0,
        }
        
        pending = await self.list_pending()
        stats["total_pending"] = len(pending)
        
        if not self._jetstream_enabled:
            # No JetStream, all messages are local only
            stats["local_only"] = len(pending)
            return stats
        
        for entry in pending:
            if entry.jetstream_published and entry.jetstream_sequence:
                # Already replicated to JetStream
                stats["jetstream_already_replicated"] += 1
            else:
                # Not yet replicated, re-publish
                try:
                    ack = await self._jetstream_publisher.publish_with_confirmation(
                        subject=entry.target_topic,
                        envelope=entry.envelope,
                        timeout_seconds=5.0,
                    )
                    entry.jetstream_sequence = ack.sequence
                    entry.jetstream_stream = ack.stream
                    entry.jetstream_published = True
                    await self._append_entry(entry)
                    stats["jetstream_republished"] += 1
                except Exception as e:
                    print(f"Warning: JetStream republish failed for {entry.entry_id}: {e}")
                    stats["jetstream_failed"] += 1
        
        return stats


# Singleton instance (will be created in kernel init)
_outbox_instance: Optional[DurableOutbox] = None


async def get_outbox(root_dir: str = None) -> DurableOutbox:
    """
    Get or create the global DurableOutbox instance.
    
    Args:
        root_dir: Root directory for outbox data
    
    Returns:
        DurableOutbox singleton
    """
    global _outbox_instance
    if _outbox_instance is None:
        _outbox_instance = DurableOutbox(root_dir)
        await _outbox_instance._load_entries()
    return _outbox_instance
