"""
Phase 3.1: Receiver Deduplication Log

Prevents duplicate processing of retransmitted messages by tracking received message IDs.

Design:
- In-memory storage for single-process hive (with SQLite upgrade path)
- Records message_id, source_topic, received_utc
- TTL-based cleanup to prevent unbounded growth
- Thread-safe via asyncio lock

Usage:
    dedup = ReceiverDedupLog()
    
    # Check if message is duplicate
    if await dedup.is_duplicate(message_id):
        logger.debug(f"Duplicate message {message_id} - skipping")
        return
    
    # Record new message
    await dedup.record_received(message_id, source_topic, datetime.utcnow())
    
    # Process message...
    await process_operation(envelope)
"""

import asyncio
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any
from loguru import logger


@dataclass
class DedupEntry:
    """
    Single entry in deduplication log.
    
    Attributes:
        message_id: Unique message identifier (from envelope)
        source_topic: NATS/transport topic message came from
        received_utc: Timestamp when first received (ISO 8601)
        processed: Whether message was successfully processed
    """
    message_id: str
    source_topic: str
    received_utc: str  # ISO 8601 format
    processed: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DedupEntry":
        """Create from dictionary."""
        return cls(**data)
    
    def is_expired(self, ttl_hours: int) -> bool:
        """Check if entry has exceeded TTL."""
        # Handle both 'Z' suffix and already has +00:00
        utc_str = self.received_utc
        if utc_str.endswith('Z'):
            utc_str = utc_str.replace('Z', '+00:00')
        received = datetime.fromisoformat(utc_str)
        ttl_delta = timedelta(hours=ttl_hours)
        now = datetime.now(received.tzinfo) if received.tzinfo else datetime.now(timezone.utc)
        return now > (received + ttl_delta)


class ReceiverDedupLog:
    """
    Track received message IDs to prevent duplicate processing.
    
    Storage Strategy:
    - In-memory dict for fast lookups (single-process)
    - Optional file-based persistence (JSON lines)
    - Future: SQLite for distributed/durable dedup
    
    Thread Safety:
    - All operations protected by asyncio lock
    - Safe for concurrent access from multiple coroutines
    
    Cleanup:
    - TTL-based expiration (default: 7 days)
    - Automatic cleanup on startup
    - Manual cleanup via cleanup_old()
    """
    
    def __init__(
        self,
        storage_path: Optional[Path] = None,
        ttl_hours: int = 168,  # 7 days default
        enable_persistence: bool = True
    ):
        """
        Initialize receiver dedup log.
        
        Args:
            storage_path: Path to store dedup log (defaults to .aas/reliability/dedup.jsonl)
            ttl_hours: Time-to-live for entries before cleanup (default 168h = 7 days)
            enable_persistence: Whether to persist dedup log to disk
        """
        if storage_path is None:
            storage_path = Path.cwd() / ".aas" / "reliability" / "dedup.jsonl"
        
        self.storage_path = storage_path
        self.ttl_hours = ttl_hours
        self.enable_persistence = enable_persistence
        
        # In-memory index: message_id -> DedupEntry
        self._entries: Dict[str, DedupEntry] = {}
        self._lock = asyncio.Lock()
        
        # Ensure storage directory exists
        if self.enable_persistence:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Load existing entries on init
        asyncio.create_task(self._load_entries())
    
    async def _load_entries(self) -> None:
        """Load existing entries from disk on startup."""
        if not self.enable_persistence or not self.storage_path.exists():
            return
        
        async with self._lock:
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        if not line.strip():
                            continue
                        
                        try:
                            data = json.loads(line)
                            entry = DedupEntry.from_dict(data)
                            
                            # Skip expired entries during load
                            if not entry.is_expired(self.ttl_hours):
                                self._entries[entry.message_id] = entry
                        except Exception as e:
                            logger.warning(f"Failed to parse dedup entry: {e}")
                            continue
                
                logger.info(
                    f"Loaded {len(self._entries)} dedup entries from {self.storage_path}"
                )
            except Exception as e:
                logger.error(f"Failed to load dedup log: {e}")
    
    async def _persist_entry(self, entry: DedupEntry) -> None:
        """Append entry to persistent storage."""
        if not self.enable_persistence:
            return
        
        try:
            with open(self.storage_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(entry.to_dict()) + '\n')
        except Exception as e:
            logger.warning(f"Failed to persist dedup entry: {e}")
    
    async def is_duplicate(self, message_id: str) -> bool:
        """
        Check if message has already been received.
        
        Args:
            message_id: Message identifier to check
            
        Returns:
            True if message is duplicate (already seen), False if new
        """
        async with self._lock:
            return message_id in self._entries
    
    async def record_received(
        self,
        message_id: str,
        source_topic: str,
        received_utc: Optional[datetime] = None
    ) -> bool:
        """
        Record that we've received this message.
        
        Args:
            message_id: Unique message identifier
            source_topic: Topic/subject message came from
            received_utc: When received (defaults to now)
            
        Returns:
            True if this is first time (new), False if duplicate
        """
        if received_utc is None:
            received_utc = datetime.now(timezone.utc)
        
        async with self._lock:
            # Check if already exists
            if message_id in self._entries:
                return False  # Duplicate
            
            # Create new entry
            entry = DedupEntry(
                message_id=message_id,
                source_topic=source_topic,
                received_utc=received_utc.isoformat()
            )
            
            self._entries[message_id] = entry
            
            # Persist to disk
            await self._persist_entry(entry)
            
            return True  # New message
    
    async def mark_processed(self, message_id: str) -> bool:
        """
        Mark message as successfully processed.
        
        Args:
            message_id: Message to mark processed
            
        Returns:
            True if marked, False if not found
        """
        async with self._lock:
            if message_id not in self._entries:
                return False
            
            self._entries[message_id].processed = True
            return True
    
    async def cleanup_old(
        self,
        older_than_hours: Optional[int] = None
    ) -> int:
        """
        Remove entries older than TTL.
        
        Args:
            older_than_hours: Custom TTL (uses instance default if None)
            
        Returns:
            Number of entries removed
        """
        if older_than_hours is None:
            older_than_hours = self.ttl_hours
        
        async with self._lock:
            original_count = len(self._entries)
            
            # Find expired entries
            expired_ids = [
                msg_id for msg_id, entry in self._entries.items()
                if entry.is_expired(older_than_hours)
            ]
            
            # Remove expired
            for msg_id in expired_ids:
                del self._entries[msg_id]
            
            removed_count = len(expired_ids)
            
            if removed_count > 0:
                logger.debug(f"Removed {removed_count} expired dedup entries")
                
                # Rewrite file if persistence enabled
                if self.enable_persistence:
                    await self._rewrite_storage()
            
            return removed_count
    
    async def _rewrite_storage(self) -> None:
        """Rewrite storage file with current entries."""
        if not self.enable_persistence:
            return
        
        try:
            # Write to temp file
            temp_path = self.storage_path.with_suffix('.tmp')
            with open(temp_path, 'w', encoding='utf-8') as f:
                for entry in self._entries.values():
                    f.write(json.dumps(entry.to_dict()) + '\n')
            
            # Atomic replace
            temp_path.replace(self.storage_path)
        except Exception as e:
            logger.error(f"Failed to rewrite dedup storage: {e}")
    
    async def get_stats(self) -> Dict[str, Any]:
        """
        Get deduplication log statistics.
        
        Returns:
            Dictionary with metrics:
            - total_entries: Total tracked messages
            - processed_count: Messages marked processed
            - pending_count: Messages not yet processed
            - oldest_entry_age: Age of oldest entry in hours
        """
        async with self._lock:
            total = len(self._entries)
            processed = sum(1 for e in self._entries.values() if e.processed)
            
            oldest_age = None
            if self._entries:
                oldest_entry = min(
                    self._entries.values(),
                    key=lambda e: e.received_utc
                )
                utc_str = oldest_entry.received_utc
                if utc_str.endswith('Z'):
                    utc_str = utc_str.replace('Z', '+00:00')
                received = datetime.fromisoformat(utc_str)
                now = datetime.now(timezone.utc)
                age_delta = now - received
                oldest_age = age_delta.total_seconds() / 3600  # hours
            
            return {
                "total_entries": total,
                "processed_count": processed,
                "pending_count": total - processed,
                "oldest_entry_age_hours": oldest_age,
                "ttl_hours": self.ttl_hours,
                "persistence_enabled": self.enable_persistence
            }
    
    async def list_entries(
        self,
        limit: int = 100,
        processed_only: bool = False,
        pending_only: bool = False
    ) -> List[DedupEntry]:
        """
        List dedup entries.
        
        Args:
            limit: Maximum entries to return
            processed_only: Only return processed messages
            pending_only: Only return unprocessed messages
            
        Returns:
            List of DedupEntry objects
        """
        async with self._lock:
            entries = list(self._entries.values())
            
            # Filter by processed status
            if processed_only:
                entries = [e for e in entries if e.processed]
            elif pending_only:
                entries = [e for e in entries if not e.processed]
            
            # Sort by received time (newest first)
            entries.sort(key=lambda e: e.received_utc, reverse=True)
            
            return entries[:limit]


# Singleton instance (optional - can create multiple instances)
_dedup_instance: Optional[ReceiverDedupLog] = None


async def get_dedup_log(
    storage_path: Optional[Path] = None,
    ttl_hours: int = 168
) -> ReceiverDedupLog:
    """
    Get or create singleton dedup log instance.
    
    Args:
        storage_path: Path to dedup log storage
        ttl_hours: TTL for entries (default 7 days)
        
    Returns:
        ReceiverDedupLog instance
    """
    global _dedup_instance
    
    if _dedup_instance is None:
        _dedup_instance = ReceiverDedupLog(
            storage_path=storage_path,
            ttl_hours=ttl_hours
        )
        # Wait for load to complete
        await asyncio.sleep(0.1)  # Give _load_entries task time to start
    
    return _dedup_instance
