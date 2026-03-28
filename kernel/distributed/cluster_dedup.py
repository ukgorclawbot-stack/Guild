"""
Cross-Cluster Deduplication

Handles:
- Preventing duplicate incident execution across cluster
- Distributed dedup with JetStream KV store
- TTL-based dedup entry cleanup
- Conflict resolution
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Dict, Set
import hashlib
import time

from .jetstream_integration import JetStreamClient
from .exceptions import DeduplicationError


@dataclass
class DedupEntry:
    """Dedup entry for tracking seen incidents"""

    incident_id: str
    cluster_node_id: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(
        default_factory=lambda: datetime.utcnow() + timedelta(hours=1)
    )
    fingerprint: Optional[str] = None

    def is_expired(self) -> bool:
        """Check if dedup entry is expired"""
        return datetime.utcnow() > self.expires_at

    def remaining_seconds(self) -> float:
        """Get remaining TTL in seconds"""
        remaining = (self.expires_at - datetime.utcnow()).total_seconds()
        return max(0, remaining)

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "incident_id": self.incident_id,
            "cluster_node_id": self.cluster_node_id,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "fingerprint": self.fingerprint,
        }


class DedupKeyGenerator:
    """Generates dedup keys for incidents"""

    def generate_key(self, incident_id: str) -> str:
        """Generate KV key for incident"""
        return f"dedup:incident:{incident_id}"

    def generate_fingerprint(self, incident_data: Dict) -> str:
        """Generate fingerprint from incident data"""
        # Create deterministic hash from incident data
        data_str = str(sorted(incident_data.items()))
        return hashlib.sha256(data_str.encode()).hexdigest()


class ClusterDeduplicator:
    """Coordinates deduplication across cluster"""

    def __init__(
        self, js_client: JetStreamClient, cluster_node_id: str, ttl_seconds: int = 3600
    ):
        self.js_client = js_client
        self.cluster_node_id = cluster_node_id
        self.ttl_seconds = ttl_seconds
        self._local_dedup: Dict[str, DedupEntry] = {}
        self._key_gen = DedupKeyGenerator()

    async def check_duplicate(
        self, incident_id: str, incident_data: Optional[Dict] = None
    ) -> bool:
        """Check if incident is a duplicate"""
        key = self._key_gen.generate_key(incident_id)

        # Check JetStream KV store for existing entry
        try:
            entry_data = await self.js_client.kv_get(key)
            if entry_data:
                # Entry exists, incident is duplicate
                entry = self._deserialize_entry(entry_data)
                if not entry.is_expired():
                    return True
                # Entry expired, allow reprocessing
                await self.js_client.kv_delete(key)
        except Exception:
            # KV store error, fall back to local cache
            pass

        # Check local cache
        if incident_id in self._local_dedup:
            entry = self._local_dedup[incident_id]
            if not entry.is_expired():
                return True
            else:
                del self._local_dedup[incident_id]

        return False

    async def record_seen(
        self, incident_id: str, incident_data: Optional[Dict] = None
    ) -> DedupEntry:
        """Record that we've seen an incident"""
        fingerprint = None
        if incident_data:
            fingerprint = self._key_gen.generate_fingerprint(incident_data)

        entry = DedupEntry(
            incident_id=incident_id,
            cluster_node_id=self.cluster_node_id,
            fingerprint=fingerprint,
        )

        # Store in JetStream KV
        key = self._key_gen.generate_key(incident_id)
        try:
            await self.js_client.kv_put(key, entry.to_dict())
        except Exception:
            # KV store error, continue with local cache
            pass

        # Also store in local cache
        self._local_dedup[incident_id] = entry

        return entry

    async def cleanup_expired(self) -> int:
        """Clean up expired dedup entries"""
        cleaned_count = 0

        # Clean up local cache
        expired_keys = []
        for incident_id, entry in self._local_dedup.items():
            if entry.is_expired():
                expired_keys.append(incident_id)

        for key in expired_keys:
            del self._local_dedup[key]
            cleaned_count += 1

        # Clean up JetStream KV (optional, depends on TTL config)
        # In real implementation, KV store TTL would auto-expire

        return cleaned_count

    def get_local_cache_size(self) -> int:
        """Get size of local dedup cache"""
        return len(self._local_dedup)

    def clear_local_cache(self) -> None:
        """Clear local dedup cache"""
        self._local_dedup.clear()

    def _deserialize_entry(self, data: dict) -> DedupEntry:
        """Deserialize dedup entry from dictionary"""
        return DedupEntry(
            incident_id=data["incident_id"],
            cluster_node_id=data["cluster_node_id"],
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            fingerprint=data.get("fingerprint"),
        )


class DistributedDedup:
    """Distributed deduplication manager for multi-node coordination"""

    def __init__(self, deduplicators: Dict[str, ClusterDeduplicator]):
        """Initialize with deduplicators for each node"""
        self.deduplicators = deduplicators

    async def check_duplicate_across_cluster(
        self, incident_id: str
    ) -> tuple[bool, Optional[str]]:
        """Check if incident is duplicate across entire cluster"""
        for node_id, dedup in self.deduplicators.items():
            if await dedup.check_duplicate(incident_id):
                return True, node_id

        return False, None

    async def record_across_cluster(
        self,
        incident_id: str,
        source_node_id: str,
        incident_data: Optional[Dict] = None,
    ) -> DedupEntry:
        """Record incident seen on specific node"""
        # Record on source node
        if source_node_id in self.deduplicators:
            return await self.deduplicators[source_node_id].record_seen(
                incident_id, incident_data
            )

        raise DeduplicationError(f"Node {source_node_id} not found")

    async def cleanup_all(self) -> Dict[str, int]:
        """Clean up expired entries on all nodes"""
        cleanup_results = {}
        for node_id, dedup in self.deduplicators.items():
            try:
                cleaned_count = await dedup.cleanup_expired()
                cleanup_results[node_id] = cleaned_count
            except Exception as e:
                cleanup_results[node_id] = -1  # Error indicator

        return cleanup_results

    def get_cluster_cache_size(self) -> int:
        """Get total cache size across cluster"""
        return sum(
            dedup.get_local_cache_size() for dedup in self.deduplicators.values()
        )
