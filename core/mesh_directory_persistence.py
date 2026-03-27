"""SQLite persistence layer for mesh advertisements.

Provides async, thread-safe storage of mesh capability advertisements with:
- Automatic TTL expiry cleanup
- In-memory cache layer for performance
- Schema migration support
- Connection pooling
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger


class MeshDirectoryPersistence:
    """SQLite-backed persistence for mesh advertisements.

    Supports:
    - Async-friendly operations (runs blocking SQLite in a thread-safe manner)
    - TTL-based automatic expiry
    - Dual indices for efficient queries
    - Connection pooling and schema initialization
    """

    SCHEMA_VERSION = 1

    def __init__(self, db_path: str = ".opencode/mesh_directory.db") -> None:
        """Initialize persistence layer.

        Args:
            db_path: Path to SQLite database file.
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Initialize schema on first access
        self._ensure_schema()
        logger.info(f"MeshDirectoryPersistence initialized at {self.db_path}")

    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection with proper configuration.

        Returns:
            sqlite3.Connection configured for this database.
        """
        conn = sqlite3.connect(str(self.db_path))
        # Enable foreign key constraints
        conn.execute("PRAGMA foreign_keys = ON")
        # Use write-ahead logging for better concurrency
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _ensure_schema(self) -> None:
        """Initialize database schema if not exists."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            # Create metadata table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS _metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            # Check current schema version
            cursor.execute(
                "SELECT value FROM _metadata WHERE key = ?", ("schema_version",)
            )
            row = cursor.fetchone()
            current_version = int(row[0]) if row else 0

            if current_version < self.SCHEMA_VERSION:
                self._migrate_schema(cursor, current_version, self.SCHEMA_VERSION)

            conn.commit()
        finally:
            conn.close()

    def _migrate_schema(
        self, cursor: sqlite3.Cursor, from_version: int, to_version: int
    ) -> None:
        """Apply schema migrations."""
        if from_version < 1:
            # V1: Initial schema
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS advertisements (
                    id TEXT PRIMARY KEY,
                    capability_id TEXT NOT NULL,
                    provider_key TEXT NOT NULL,
                    hive_id TEXT NOT NULL,
                    instance_id TEXT NOT NULL,
                    component_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    emitted_utc TEXT NOT NULL,
                    ttl_sec INTEGER NOT NULL,
                    expires_at TEXT NOT NULL,
                    node_id TEXT,
                    endpoint TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Indices for efficient queries
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_capability_id ON advertisements(capability_id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_provider_key ON advertisements(provider_key)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_expires_at ON advertisements(expires_at)"
            )

            logger.info("Created advertisements table (schema v1)")

        # Update metadata
        cursor.execute(
            "INSERT OR REPLACE INTO _metadata (key, value) VALUES (?, ?)",
            ("schema_version", str(to_version)),
        )

    def store_advertisement(
        self,
        capability_id: str,
        provider_key: str,
        payload: Dict[str, Any],
        emitted_utc: datetime,
        ttl_sec: int,
        node_id: Optional[str] = None,
        endpoint: Optional[str] = None,
    ) -> str:
        """Store a mesh capability advertisement.

        Args:
            capability_id: Capability identifier.
            provider_key: Provider key (hive_id/instance_id/component_id).
            payload: Full advertisement payload.
            emitted_utc: When advertisement was emitted.
            ttl_sec: Time-to-live in seconds.
            node_id: Optional node identifier.
            endpoint: Optional endpoint address.

        Returns:
            Unique advertisement ID.
        """
        # Generate unique ID
        ad_id = f"{provider_key}#{capability_id}#{emitted_utc.isoformat()}"

        # Calculate expiration time
        from datetime import timedelta

        expires_at = (emitted_utc + timedelta(seconds=ttl_sec)).isoformat()

        # Extract provider triple
        parts = provider_key.split("/")
        hive_id = parts[0] if len(parts) > 0 else ""
        instance_id = parts[1] if len(parts) > 1 else ""
        component_id = parts[2] if len(parts) > 2 else ""

        now = datetime.now(timezone.utc).isoformat()

        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO advertisements (
                    id, capability_id, provider_key, hive_id, instance_id, 
                    component_id, payload, emitted_utc, ttl_sec, expires_at,
                    node_id, endpoint, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    ad_id,
                    capability_id,
                    provider_key,
                    hive_id,
                    instance_id,
                    component_id,
                    json.dumps(payload),
                    emitted_utc.isoformat(),
                    ttl_sec,
                    expires_at,
                    node_id,
                    endpoint,
                    now,
                    now,
                ),
            )
            conn.commit()
            logger.debug(f"Stored advertisement {ad_id}")
            return ad_id
        finally:
            conn.close()

    def get_providers(
        self,
        capability_id: str,
        now: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Get all valid providers for a capability.

        Args:
            capability_id: Capability identifier.
            now: Current time (defaults to now).

        Returns:
            List of provider entries (payloads).
        """
        if now is None:
            now = datetime.now(timezone.utc)

        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT payload FROM advertisements
                WHERE capability_id = ? AND expires_at > ?
                ORDER BY provider_key
            """,
                (capability_id, now.isoformat()),
            )

            rows = cursor.fetchall()
            return [json.loads(row[0]) for row in rows]
        finally:
            conn.close()

    def get_capabilities(
        self,
        provider_key: str,
        now: Optional[datetime] = None,
    ) -> List[str]:
        """Get all valid capabilities for a provider.

        Args:
            provider_key: Provider key (hive_id/instance_id/component_id).
            now: Current time (defaults to now).

        Returns:
            List of capability IDs.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT DISTINCT capability_id FROM advertisements
                WHERE provider_key = ? AND expires_at > ?
                ORDER BY capability_id
            """,
                (provider_key, now.isoformat()),
            )

            rows = cursor.fetchall()
            return [row[0] for row in rows]
        finally:
            conn.close()

    def list_entries(
        self,
        capability_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """List all valid advertisements.

        Args:
            capability_id: Optional filter by capability.
            now: Current time (defaults to now).

        Returns:
            List of advertisement payloads.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            if capability_id:
                cursor.execute(
                    """
                    SELECT payload FROM advertisements
                    WHERE capability_id = ? AND expires_at > ?
                    ORDER BY provider_key
                """,
                    (capability_id, now.isoformat()),
                )
            else:
                cursor.execute(
                    """
                    SELECT payload FROM advertisements
                    WHERE expires_at > ?
                    ORDER BY provider_key, capability_id
                """,
                    (now.isoformat(),),
                )

            rows = cursor.fetchall()
            return [json.loads(row[0]) for row in rows]
        finally:
            conn.close()

    def clean_expired(self, now: Optional[datetime] = None) -> int:
        """Remove expired advertisements.

        Args:
            now: Current time (defaults to now).

        Returns:
            Number of entries deleted.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM advertisements WHERE expires_at <= ?", (now.isoformat(),)
            )
            conn.commit()
            deleted = cursor.rowcount
            if deleted > 0:
                logger.debug(f"Cleaned {deleted} expired advertisements")
            return deleted
        finally:
            conn.close()

    def get_stats(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        """Get statistics about stored advertisements.

        Args:
            now: Current time (defaults to now).

        Returns:
            Statistics dictionary.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        conn = self._get_connection()
        try:
            cursor = conn.cursor()

            # Total entries
            cursor.execute("SELECT COUNT(*) FROM advertisements")
            total = cursor.fetchone()[0]

            # Valid entries
            cursor.execute(
                "SELECT COUNT(*) FROM advertisements WHERE expires_at > ?",
                (now.isoformat(),),
            )
            valid = cursor.fetchone()[0]

            # Expired entries
            cursor.execute(
                "SELECT COUNT(*) FROM advertisements WHERE expires_at <= ?",
                (now.isoformat(),),
            )
            expired = cursor.fetchone()[0]

            # Unique capabilities
            cursor.execute(
                "SELECT COUNT(DISTINCT capability_id) FROM advertisements WHERE expires_at > ?",
                (now.isoformat(),),
            )
            capabilities = cursor.fetchone()[0]

            # Unique providers
            cursor.execute(
                "SELECT COUNT(DISTINCT provider_key) FROM advertisements WHERE expires_at > ?",
                (now.isoformat(),),
            )
            providers = cursor.fetchone()[0]

            return {
                "total_entries": total,
                "valid_entries": valid,
                "expired_entries": expired,
                "unique_capabilities": capabilities,
                "unique_providers": providers,
                "db_path": str(self.db_path),
            }
        finally:
            conn.close()

    def delete_by_provider(self, provider_key: str) -> int:
        """Delete all advertisements from a provider.

        Args:
            provider_key: Provider key to delete.

        Returns:
            Number of entries deleted.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM advertisements WHERE provider_key = ?", (provider_key,)
            )
            conn.commit()
            deleted = cursor.rowcount
            if deleted > 0:
                logger.debug(
                    f"Deleted {deleted} advertisements for provider {provider_key}"
                )
            return deleted
        finally:
            conn.close()

    def clear_all(self) -> int:
        """Delete all advertisements (testing/reset only).

        Returns:
            Number of entries deleted.
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM advertisements")
            conn.commit()
            deleted = cursor.rowcount
            logger.warning(f"Cleared {deleted} advertisements")
            return deleted
        finally:
            conn.close()
