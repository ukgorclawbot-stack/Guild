"""
Durable Outbox - Write-ahead logging for guaranteed message delivery.

Implements file-based persistence of outgoing messages with state tracking:
- PENDING: Message written but not yet sent
- SENT: Message sent but not yet acknowledged
- ACKED: Message delivered and acknowledged (ready for cleanup)

Startup replay ensures no messages are lost on restart.
"""

import json
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from enum import Enum
from pathlib import Path


class OutboxEntryState(Enum):
    """State of an outbox entry."""

    PENDING = "pending"  # Written but not sent
    SENT = "sent"  # Sent but not acknowledged
    ACKED = "acked"  # Delivered and acknowledged


@dataclass
class OutboxEntry:
    """Single message in the outbox."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    state: OutboxEntryState = OutboxEntryState.PENDING
    service_name: str = ""
    message_type: str = ""
    payload: Dict = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    sent_at: Optional[str] = None
    acked_at: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    error_message: Optional[str] = None

    def to_dict(self) -> Dict:
        """Serialize to dict for file storage."""
        return {
            "id": self.id,
            "state": self.state.value,
            "service_name": self.service_name,
            "message_type": self.message_type,
            "payload": self.payload,
            "created_at": self.created_at,
            "sent_at": self.sent_at,
            "acked_at": self.acked_at,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "error_message": self.error_message,
        }

    @staticmethod
    def from_dict(d: Dict) -> "OutboxEntry":
        """Deserialize from dict."""
        entry = OutboxEntry(
            id=d.get("id", str(uuid.uuid4())),
            state=OutboxEntryState(d.get("state", "pending")),
            service_name=d.get("service_name", ""),
            message_type=d.get("message_type", ""),
            payload=d.get("payload", {}),
            created_at=d.get("created_at", datetime.utcnow().isoformat() + "Z"),
            sent_at=d.get("sent_at"),
            acked_at=d.get("acked_at"),
            retry_count=d.get("retry_count", 0),
            max_retries=d.get("max_retries", 3),
            error_message=d.get("error_message"),
        )
        return entry


class DurableOutbox:
    """
    File-based write-ahead log for guaranteed message delivery.

    Persists messages before sending, tracks state changes, and supports
    startup replay to recover undelivered messages.

    Thread-safe (requires external locking for concurrent access).
    """

    def __init__(self, storage_dir: str = "./outbox"):
        """
        Initialize durable outbox.

        Args:
            storage_dir: Directory to store outbox files
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        # Main outbox file (append-only log)
        self.outbox_file = self.storage_dir / "outbox.jsonl"

        # Index for fast lookups (in-memory, can be rebuilt from log)
        self._entries: Dict[str, OutboxEntry] = {}

        # Load existing entries from file
        self._load_from_file()

    def _load_from_file(self) -> None:
        """Load all entries from outbox file."""
        if not self.outbox_file.exists():
            return

        try:
            with open(self.outbox_file, "r") as f:
                for line in f:
                    if line.strip():
                        data = json.loads(line)
                        entry = OutboxEntry.from_dict(data)
                        self._entries[entry.id] = entry
        except (json.JSONDecodeError, IOError) as e:
            # Log but don't fail - partial file corruption is acceptable
            print(f"Warning: Could not load outbox file: {e}")

    def write_message(
        self,
        service_name: str,
        message_type: str,
        payload: Dict,
        entry_id: Optional[str] = None,
    ) -> OutboxEntry:
        """
        Write a message to the outbox before sending.

        Args:
            service_name: Target service name
            message_type: Type of message
            payload: Message payload (dict)
            entry_id: Optional specific ID (for idempotency)

        Returns:
            OutboxEntry that was created
        """
        entry = OutboxEntry(
            id=entry_id or str(uuid.uuid4()),
            state=OutboxEntryState.PENDING,
            service_name=service_name,
            message_type=message_type,
            payload=payload.copy(),
        )

        # Store in memory
        self._entries[entry.id] = entry

        # Append to file (append-only, immutable history)
        self._append_entry_to_file(entry)

        return entry

    def _append_entry_to_file(self, entry: OutboxEntry) -> None:
        """Append entry to outbox file."""
        with open(self.outbox_file, "a") as f:
            f.write(json.dumps(entry.to_dict()) + "\n")

    def mark_sent(self, entry_id: str) -> Optional[OutboxEntry]:
        """
        Mark entry as sent (waiting for acknowledgment).

        Args:
            entry_id: ID of entry to mark

        Returns:
            Updated entry, or None if not found
        """
        if entry_id not in self._entries:
            return None

        entry = self._entries[entry_id]
        if entry.state != OutboxEntryState.PENDING:
            return None

        entry.state = OutboxEntryState.SENT
        entry.sent_at = datetime.utcnow().isoformat() + "Z"
        entry.retry_count = 0

        self._update_entry_in_file(entry)
        return entry

    def mark_acked(self, entry_id: str) -> Optional[OutboxEntry]:
        """
        Mark entry as acknowledged (delivery confirmed).

        Args:
            entry_id: ID of entry to mark

        Returns:
            Updated entry, or None if not found
        """
        if entry_id not in self._entries:
            return None

        entry = self._entries[entry_id]
        if entry.state not in [OutboxEntryState.PENDING, OutboxEntryState.SENT]:
            return None

        entry.state = OutboxEntryState.ACKED
        entry.acked_at = datetime.utcnow().isoformat() + "Z"

        self._update_entry_in_file(entry)
        return entry

    def mark_failed(self, entry_id: str, error: str) -> Optional[OutboxEntry]:
        """
        Mark entry as failed with error message.

        Args:
            entry_id: ID of entry
            error: Error message

        Returns:
            Updated entry, or None if not found
        """
        if entry_id not in self._entries:
            return None

        entry = self._entries[entry_id]
        entry.error_message = error
        entry.retry_count += 1

        self._update_entry_in_file(entry)
        return entry

    def _update_entry_in_file(self, entry: OutboxEntry) -> None:
        """Update entry in file (rewrite entire file)."""
        # For simplicity, we rewrite the entire file
        # In production, could use a more sophisticated append-log with compaction
        with open(self.outbox_file, "w") as f:
            for e_id in sorted(self._entries.keys()):
                e = self._entries[e_id]
                f.write(json.dumps(e.to_dict()) + "\n")

    def get_entry(self, entry_id: str) -> Optional[OutboxEntry]:
        """Get entry by ID."""
        return self._entries.get(entry_id)

    def list_pending(self) -> List[OutboxEntry]:
        """List all PENDING entries (not yet sent)."""
        return [
            e for e in self._entries.values() if e.state == OutboxEntryState.PENDING
        ]

    def list_sent(self) -> List[OutboxEntry]:
        """List all SENT entries (sent but not acked)."""
        return [e for e in self._entries.values() if e.state == OutboxEntryState.SENT]

    def list_all(self, state: Optional[OutboxEntryState] = None) -> List[OutboxEntry]:
        """
        List all entries, optionally filtered by state.

        Args:
            state: Optional state to filter by

        Returns:
            List of matching entries
        """
        if state:
            return [e for e in self._entries.values() if e.state == state]
        return list(self._entries.values())

    def cleanup_acked(self, older_than_hours: int = 24) -> int:
        """
        Remove acknowledged entries older than specified duration.

        Args:
            older_than_hours: Remove entries acked longer ago than this

        Returns:
            Number of entries removed
        """
        cutoff_time = datetime.utcnow() - timedelta(hours=older_than_hours)
        cutoff_iso = cutoff_time.isoformat() + "Z"

        to_remove = []
        for entry_id, entry in self._entries.items():
            if (
                entry.state == OutboxEntryState.ACKED
                and entry.acked_at
                and entry.acked_at < cutoff_iso
            ):
                to_remove.append(entry_id)

        # Remove from memory
        for entry_id in to_remove:
            del self._entries[entry_id]

        # Rewrite file without removed entries
        if to_remove:
            self._update_entry_in_file(self.get_entry("dummy") or OutboxEntry())
            # Actually rewrite with remaining entries
            with open(self.outbox_file, "w") as f:
                for e_id in sorted(self._entries.keys()):
                    e = self._entries[e_id]
                    f.write(json.dumps(e.to_dict()) + "\n")

        return len(to_remove)

    def get_stats(self) -> Dict:
        """Get outbox statistics."""
        total = len(self._entries)
        pending = len(
            [e for e in self._entries.values() if e.state == OutboxEntryState.PENDING]
        )
        sent = len(
            [e for e in self._entries.values() if e.state == OutboxEntryState.SENT]
        )
        acked = len(
            [e for e in self._entries.values() if e.state == OutboxEntryState.ACKED]
        )

        return {
            "total_entries": total,
            "pending": pending,
            "sent": sent,
            "acked": acked,
            "file_size_bytes": self.outbox_file.stat().st_size
            if self.outbox_file.exists()
            else 0,
        }

    def replay_pending(self) -> List[OutboxEntry]:
        """
        Get all entries that need to be resent (PENDING or SENT).

        Called at startup to recover from failures.

        Returns:
            List of entries to resend
        """
        return [
            e
            for e in self._entries.values()
            if e.state in [OutboxEntryState.PENDING, OutboxEntryState.SENT]
        ]

    def clear_all(self) -> None:
        """Clear all entries (for testing)."""
        self._entries.clear()
        if self.outbox_file.exists():
            self.outbox_file.unlink()


# Global singleton
_outbox_instance: Optional[DurableOutbox] = None


def get_outbox(storage_dir: str = "./outbox") -> DurableOutbox:
    """Get or create global DurableOutbox instance."""
    global _outbox_instance
    if _outbox_instance is None:
        _outbox_instance = DurableOutbox(storage_dir)
    return _outbox_instance


def reset_outbox() -> None:
    """Reset global outbox instance (for testing)."""
    global _outbox_instance
    _outbox_instance = None
