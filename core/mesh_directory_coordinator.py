"""Mesh Directory Coordinator - Best-effort capability discovery overlay.

The Mesh answers: "Who can provide capability X?"

The Mesh does NOT:
- provide delivery guarantees
- provide correctness guarantees
- replace Hive reliability (outbox/ack/replay)

Storage model:
- In-memory index with TTL expiry
- by_capability_id: Dict[str, List[ProviderEntry]]
- by_provider_key: Dict[str, Dict[str, ProviderEntry]]

Provider key format:
- f"{hive_id}/{instance_id}/{component_id}"

Expiry rule:
- entry is valid if now <= emittedUtc + ttlSec
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from loguru import logger


@dataclass
class ProviderRef:
    """Provider identity triple (+ optional nodeId and endpoint)."""

    hive_id: str
    instance_id: str
    component_id: str
    node_id: Optional[str] = None
    endpoint: Optional[str] = None

    @property
    def provider_key(self) -> str:
        """Canonical provider key: hive_id/instance_id/component_id."""
        return f"{self.hive_id}/{self.instance_id}/{self.component_id}"

    def to_dict(self) -> Dict[str, str]:
        """Convert to dictionary for serialization."""
        result = {
            "hiveId": self.hive_id,
            "instanceId": self.instance_id,
            "componentId": self.component_id,
        }
        if self.node_id:
            result["nodeId"] = self.node_id
        if self.endpoint:
            result["endpoint"] = self.endpoint
        return result

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> ProviderRef:
        """Create from dictionary (typically from JSON schema)."""
        return ProviderRef(
            hive_id=data["hiveId"],
            instance_id=data["instanceId"],
            component_id=data["componentId"],
            node_id=data.get("nodeId"),
            endpoint=data.get("endpoint"),
        )


@dataclass
class ContractRef:
    """Contract reference with metadata."""

    id: str
    name: str
    version: str
    direction: str

    def to_dict(self) -> Dict[str, str]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "direction": self.direction,
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> ContractRef:
        """Create from dictionary."""
        return ContractRef(
            id=data["id"],
            name=data["name"],
            version=data["version"],
            direction=data["direction"],
        )


@dataclass
class ProviderEntry:
    """Single provider entry in the mesh directory."""

    capability_id: str
    provider: ProviderRef
    transports: List[str]
    emitted_utc: datetime
    ttl_sec: int
    contracts: List[ContractRef] = field(default_factory=list)
    labels: Dict[str, str] = field(default_factory=dict)

    @property
    def expires_at(self) -> datetime:
        """Compute expiration timestamp (emitted_utc + ttl_sec)."""
        return self.emitted_utc + timedelta(seconds=self.ttl_sec)

    def is_valid(self, now: Optional[datetime] = None) -> bool:
        """Check if entry is still valid (not expired)."""
        if now is None:
            now = datetime.now(timezone.utc)
        return now <= self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "capabilityId": self.capability_id,
            "provider": self.provider.to_dict(),
            "transports": self.transports,
            "emittedUtc": self.emitted_utc.isoformat(),
            "ttlSec": self.ttl_sec,
            "contracts": [c.to_dict() for c in self.contracts],
            "labels": self.labels,
            "expiresAt": self.expires_at.isoformat(),
        }

    @staticmethod
    def from_advertisement(
        advertisement: Dict[str, Any],
    ) -> ProviderEntry:
        """Create from MeshCapabilityAdvertisement payload."""
        # Parse emittedUtc (expected RFC3339)
        emitted_str = advertisement["emittedUtc"]
        if isinstance(emitted_str, str):
            # Handle RFC3339 format
            emitted_utc = _parse_rfc3339(emitted_str)
        else:
            emitted_utc = emitted_str

        # Parse contracts if present
        contracts = []
        if "contracts" in advertisement:
            for contract_data in advertisement["contracts"]:
                contracts.append(ContractRef.from_dict(contract_data))

        return ProviderEntry(
            capability_id=advertisement["capabilityId"],
            provider=ProviderRef.from_dict(advertisement["provider"]),
            transports=advertisement["transports"],
            emitted_utc=emitted_utc,
            ttl_sec=advertisement["ttlSec"],
            contracts=contracts,
            labels=advertisement.get("labels", {}),
        )


def _parse_rfc3339(timestamp_str: str) -> datetime:
    """Parse RFC3339 timestamp string to datetime."""
    # Handle common RFC3339 formats
    timestamp_str = timestamp_str.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(timestamp_str)
    except ValueError:
        # Fallback: try removing microseconds
        if "." in timestamp_str:
            base, frac = timestamp_str.rsplit(".", 1)
            # Keep only first 6 digits of fractional seconds
            frac = frac[:6].ljust(6, "0") if frac else "0"
            return datetime.fromisoformat(f"{base}.{frac}+00:00")
        raise


class MeshDirectoryCoordinator:
    """Best-effort capability discovery overlay.

    Maintains in-memory indices of capability advertisements with TTL-based expiry.

    Public API:
    - ingest_advertisement(advertisement: Dict[str, Any]) -> None
    - get_providers(capability_id: str) -> List[ProviderEntry]
    - get_capabilities(provider_key: str) -> List[str]
    - clean_expired(now: Optional[datetime] = None) -> int
    - list_entries(capability_id: Optional[str] = None) -> List[ProviderEntry]
    - get_stats() -> Dict[str, Any]
    """

    def __init__(self) -> None:
        """Initialize empty mesh directory."""
        # Index by capability_id -> list of ProviderEntry
        self._by_capability_id: Dict[str, List[ProviderEntry]] = {}

        # Index by provider_key -> dict of capability_id -> ProviderEntry
        self._by_provider_key: Dict[str, Dict[str, ProviderEntry]] = {}

        logger.debug("MeshDirectoryCoordinator initialized")

    def ingest_advertisement(self, advertisement: Dict[str, Any]) -> None:
        """Ingest a MeshCapabilityAdvertisement.

        Updates entries:
        - Newer advertisement from same provider replaces older state.
        - TTL is enforced at query time, not at ingestion.

        Args:
            advertisement: Dict matching MeshCapabilityAdvertisement schema.
        """
        try:
            entry = ProviderEntry.from_advertisement(advertisement)
        except (KeyError, ValueError) as e:
            logger.error(
                f"Failed to parse advertisement: {e}",
                advertisement=advertisement,
            )
            return

        capability_id = entry.capability_id
        provider_key = entry.provider.provider_key

        # Update by_capability_id index
        if capability_id not in self._by_capability_id:
            self._by_capability_id[capability_id] = []

        # Check if we already have an entry from this provider
        existing_idx = None
        for idx, existing in enumerate(self._by_capability_id[capability_id]):
            if existing.provider.provider_key == provider_key:
                existing_idx = idx
                break

        if existing_idx is not None:
            # Replace older entry
            self._by_capability_id[capability_id][existing_idx] = entry
            logger.debug(
                f"Updated capability {capability_id} for provider {provider_key}"
            )
        else:
            # Add new entry
            self._by_capability_id[capability_id].append(entry)
            logger.debug(
                f"Registered capability {capability_id} for provider {provider_key}"
            )

        # Update by_provider_key index
        if provider_key not in self._by_provider_key:
            self._by_provider_key[provider_key] = {}

        self._by_provider_key[provider_key][capability_id] = entry

    def get_providers(
        self, capability_id: str, now: Optional[datetime] = None
    ) -> List[ProviderEntry]:
        """Get providers for a capability (excludes expired entries).

        Returns entries in stable order:
        - Sorted by provider_key for deterministic results.

        Args:
            capability_id: Capability identifier (e.g., "screen.capture@1.0.0").
            now: Current time (defaults to now in UTC).

        Returns:
            List of valid ProviderEntry objects, sorted by provider_key.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        entries = self._by_capability_id.get(capability_id, [])

        # Filter valid (non-expired) entries
        valid = [e for e in entries if e.is_valid(now)]

        # Sort by provider_key for stable ordering
        valid.sort(key=lambda e: e.provider.provider_key)

        return valid

    def get_capabilities(
        self, provider_key: str, now: Optional[datetime] = None
    ) -> List[str]:
        """Get capabilities offered by a provider (excludes expired).

        Args:
            provider_key: Provider key (e.g., "local/instance-01/screen.plugin").
            now: Current time (defaults to now in UTC).

        Returns:
            Sorted list of capability IDs from this provider.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        capabilities = self._by_provider_key.get(provider_key, {})

        # Filter valid entries
        valid_caps = [
            cap_id for cap_id, entry in capabilities.items() if entry.is_valid(now)
        ]

        valid_caps.sort()
        return valid_caps

    def clean_expired(self, now: Optional[datetime] = None) -> int:
        """Remove expired entries from both indices.

        Args:
            now: Current time (defaults to now in UTC).

        Returns:
            Number of entries removed.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        removed = 0

        # Clean by_capability_id
        capabilities_to_remove = []
        for capability_id, entries in self._by_capability_id.items():
            valid_entries = [e for e in entries if e.is_valid(now)]
            removed += len(entries) - len(valid_entries)

            if not valid_entries:
                capabilities_to_remove.append(capability_id)
            else:
                self._by_capability_id[capability_id] = valid_entries

        for capability_id in capabilities_to_remove:
            del self._by_capability_id[capability_id]

        # Clean by_provider_key
        providers_to_remove = []
        for provider_key, capabilities in self._by_provider_key.items():
            valid_caps = {
                cap_id: entry
                for cap_id, entry in capabilities.items()
                if entry.is_valid(now)
            }

            if not valid_caps:
                providers_to_remove.append(provider_key)
            else:
                self._by_provider_key[provider_key] = valid_caps

        for provider_key in providers_to_remove:
            del self._by_provider_key[provider_key]

        if removed > 0:
            logger.info(f"Cleaned {removed} expired entries from mesh directory")

        return removed

    def list_entries(
        self,
        capability_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> List[ProviderEntry]:
        """List all valid entries, optionally filtered by capability.

        Args:
            capability_id: Filter by capability (optional).
            now: Current time (defaults to now in UTC).

        Returns:
            Sorted list of ProviderEntry objects.
        """
        if capability_id:
            entries = self.get_providers(capability_id, now)
        else:
            # Flatten all capabilities
            entries = []
            for cap_entries in self._by_capability_id.values():
                entries.extend(cap_entries)

            if now is None:
                now = datetime.now(timezone.utc)
            entries = [e for e in entries if e.is_valid(now)]

        # Sort by (capability_id, provider_key) for deterministic order
        entries.sort(
            key=lambda e: (e.capability_id, e.provider.provider_key),
        )
        return entries

    def get_stats(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        """Return statistics about the mesh directory.

        Args:
            now: Current time (defaults to now in UTC).

        Returns:
            Dict with keys:
            - total_entries: Total entries across all indices.
            - unique_providers: Unique provider_key values.
            - unique_capabilities: Unique capability_id values.
            - by_capability: Dict[capability_id, count].
        """
        if now is None:
            now = datetime.now(timezone.utc)

        # Count valid entries per capability
        by_capability = {}
        total_valid = 0
        for capability_id, entries in self._by_capability_id.items():
            valid_count = sum(1 for e in entries if e.is_valid(now))
            if valid_count > 0:
                by_capability[capability_id] = valid_count
                total_valid += valid_count

        unique_providers = len(
            [
                pk
                for pk, caps in self._by_provider_key.items()
                if any(e.is_valid(now) for e in caps.values())
            ]
        )

        return {
            "total_entries": total_valid,
            "unique_providers": unique_providers,
            "unique_capabilities": len(by_capability),
            "by_capability": by_capability,
        }
