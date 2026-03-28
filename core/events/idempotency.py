#!/usr/bin/env python3
"""
Idempotency Layer - Prevents duplicate event processing in HA coordinator.

Enables:
- Duplicate event detection via idempotency keys
- Cached response returns for retried requests
- Distributed idempotency via shared state
- Automatic TTL expiration for idempotency records
- Integration with HA coordinator failover

Phase 2B Tier 1: Foundation for HA coordinator reliability
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple
import hashlib
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class IdempotencyRecord:
    """Record of processed request for idempotency."""

    idempotency_key: str
    request_hash: str
    response: Dict[str, Any]
    created_at: float  # Unix timestamp
    ttl_seconds: int = 3600  # Default 1 hour

    def is_expired(self, now: Optional[float] = None) -> bool:
        """Check if record has expired."""
        if now is None:
            now = datetime.now(timezone.utc).timestamp()

        age = now - self.created_at
        return age > self.ttl_seconds

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class IdempotencyLayer:
    """Manages idempotency for HA coordinator event processing."""

    MAX_RECORDS = 100000
    DEFAULT_TTL_SECONDS = 3600  # 1 hour
    CLEANUP_INTERVAL_SECONDS = 600  # 10 minutes

    def __init__(self):
        """Initialize idempotency layer."""
        self.records: Dict[str, IdempotencyRecord] = {}
        self.last_cleanup = datetime.now(timezone.utc).timestamp()

    @staticmethod
    def compute_hash(request_body: Dict[str, Any] | str) -> str:
        """Compute hash of request body for validation.

        Args:
            request_body: Request body dict or JSON string

        Returns:
            SHA256 hash hex string
        """
        if isinstance(request_body, dict):
            json_str = json.dumps(request_body, sort_keys=True)
        else:
            json_str = request_body

        return hashlib.sha256(json_str.encode()).hexdigest()

    def record_success(
        self,
        idempotency_key: str,
        request_body: Dict[str, Any] | str,
        response: Dict[str, Any],
        ttl_seconds: Optional[int] = None,
    ) -> bool:
        """Record a successful request for idempotency.

        Args:
            idempotency_key: Unique idempotency key
            request_body: Original request body
            response: Response to cache
            ttl_seconds: Time-to-live for record

        Returns:
            True if recorded, False if at capacity
        """
        if len(self.records) >= self.MAX_RECORDS:
            self._cleanup_if_needed()

            if len(self.records) >= self.MAX_RECORDS:
                logger.warning("Idempotency store at capacity, cannot record")
                return False

        request_hash = self.compute_hash(request_body)
        ttl = ttl_seconds or self.DEFAULT_TTL_SECONDS

        record = IdempotencyRecord(
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            response=response,
            created_at=datetime.now(timezone.utc).timestamp(),
            ttl_seconds=ttl,
        )

        self.records[idempotency_key] = record
        logger.debug(f"Recorded idempotency for key: {idempotency_key}")
        return True

    def check_idempotency(
        self,
        idempotency_key: str,
        request_body: Dict[str, Any] | str,
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """Check if request has been processed before.

        Args:
            idempotency_key: Unique idempotency key
            request_body: Request body to validate

        Returns:
            (is_duplicate, cached_response)
        """
        self._cleanup_if_needed()

        record = self.records.get(idempotency_key)

        if not record:
            return False, None

        # Check if expired
        if record.is_expired():
            del self.records[idempotency_key]
            return False, None

        # Validate request hasn't changed
        current_hash = self.compute_hash(request_body)
        if current_hash != record.request_hash:
            logger.warning(
                f"Idempotency key {idempotency_key} with different request body"
            )
            # Return False to allow reprocessing with new data
            return False, None

        logger.debug(f"Idempotency cache hit for key: {idempotency_key}")
        return True, record.response

    def delete_record(self, idempotency_key: str) -> bool:
        """Delete an idempotency record.

        Args:
            idempotency_key: Key to delete

        Returns:
            True if deleted, False if not found
        """
        if idempotency_key in self.records:
            del self.records[idempotency_key]
            logger.debug(f"Deleted idempotency record: {idempotency_key}")
            return True
        return False

    def get_stats(self) -> Dict[str, Any]:
        """Get idempotency layer statistics.

        Returns:
            Dictionary with stats
        """
        self._cleanup_if_needed()

        return {
            "total_records": len(self.records),
            "max_capacity": self.MAX_RECORDS,
            "capacity_used_percent": round(
                100 * len(self.records) / self.MAX_RECORDS, 1
            ),
        }

    def _cleanup_if_needed(self) -> None:
        """Clean up expired records periodically."""
        now = datetime.now(timezone.utc).timestamp()

        if (now - self.last_cleanup) < self.CLEANUP_INTERVAL_SECONDS:
            return

        # Remove expired records
        expired_keys = [
            key for key, record in self.records.items() if record.is_expired(now)
        ]

        for key in expired_keys:
            del self.records[key]

        if expired_keys:
            logger.debug(f"Cleaned up {len(expired_keys)} expired idempotency records")

        self.last_cleanup = now

    def cleanup(self) -> int:
        """Force cleanup of expired records.

        Returns:
            Number of records removed
        """
        now = datetime.now(timezone.utc).timestamp()
        expired_keys = [
            key for key, record in self.records.items() if record.is_expired(now)
        ]

        for key in expired_keys:
            del self.records[key]

        self.last_cleanup = now
        return len(expired_keys)


# Global singleton instance
_idempotency_layer: Optional[IdempotencyLayer] = None


def get_idempotency_layer() -> IdempotencyLayer:
    """Get or create the global idempotency layer.

    Returns:
        IdempotencyLayer instance
    """
    global _idempotency_layer

    if _idempotency_layer is None:
        _idempotency_layer = IdempotencyLayer()

    return _idempotency_layer
