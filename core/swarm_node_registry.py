from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class SwarmNodeRecord:
    node_id: str
    node_type: str
    capabilities: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    first_seen: datetime = field(default_factory=datetime.now)
    last_seen: datetime = field(default_factory=datetime.now)


class SwarmNodeRegistry:
    def __init__(self, *, stale_after_sec: int = 120) -> None:
        self.nodes: Dict[str, SwarmNodeRecord] = {}
        self.stale_after_sec = stale_after_sec

    def register_node(
        self,
        node_id: str,
        node_type: str,
        capabilities: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> SwarmNodeRecord:
        now = datetime.now()
        record = self.nodes.get(node_id)
        if record is None:
            record = SwarmNodeRecord(
                node_id=node_id,
                node_type=node_type,
                capabilities=list(capabilities or []),
                metadata=dict(metadata or {}),
                first_seen=now,
                last_seen=now,
            )
            self.nodes[node_id] = record
            return record

        record.node_type = node_type or record.node_type
        if capabilities is not None:
            record.capabilities = list(capabilities)
        if metadata:
            record.metadata.update(metadata)
        record.last_seen = now
        return record

    def heartbeat(
        self,
        node_id: str,
        metadata: Optional[Dict[str, Any]] = None,
        capabilities: Optional[List[str]] = None,
    ) -> SwarmNodeRecord:
        record = self.nodes.get(node_id)
        if record is None:
            return self.register_node(
                node_id=node_id,
                node_type="external_system",
                capabilities=capabilities,
                metadata=metadata,
            )

        if capabilities is not None:
            record.capabilities = list(capabilities)
        if metadata:
            record.metadata.update(metadata)
        record.last_seen = datetime.now()
        return record

    def list_nodes(self) -> List[Dict[str, Any]]:
        now = datetime.now()
        nodes: List[Dict[str, Any]] = []
        for record in self.nodes.values():
            age_sec = (now - record.last_seen).total_seconds()
            status = "online" if age_sec <= self.stale_after_sec else "stale"
            nodes.append(
                {
                    "node_id": record.node_id,
                    "node_type": record.node_type,
                    "capabilities": record.capabilities,
                    "metadata": record.metadata,
                    "first_seen": record.first_seen.isoformat(),
                    "last_seen": record.last_seen.isoformat(),
                    "age_sec": age_sec,
                    "status": status,
                }
            )
        nodes.sort(key=lambda item: item.get("last_seen") or "", reverse=True)
        return nodes
