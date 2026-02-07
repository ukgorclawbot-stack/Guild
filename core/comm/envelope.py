from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class HiveCommEnvelope:
    """Universal-ish envelope for hive messages.

    This envelope intentionally preserves the existing fields expected by:
    - `core/module_registry.py` ACK listener (require_ack/message_id/module_id/sequence)
    - `core/module_hive_runtime.py` retry/ack tracking

    Additional fields (`schemaName`, `schemaVersion`, `kind`, `topic`) are included
    to support migration toward a single universal envelope across transports.
    """

    message_id: str
    module_id: str
    event_type: str
    payload: Dict[str, Any]
    sequence: int
    require_ack: bool
    emitted_utc: str
    kind: str = "event"
    schema_name: str = "HiveCommEnvelope"
    schema_version: str = "1.0.0"
    trace_id: Optional[str] = None
    correlation_id: Optional[str] = None
    source: Optional[Dict[str, Any]] = None

    @staticmethod
    def build(
        *,
        module_id: str,
        event_type: str,
        payload: Dict[str, Any],
        sequence: int,
        require_ack: bool,
        message_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        source: Optional[Dict[str, Any]] = None,
    ) -> "HiveCommEnvelope":
        msg_id = message_id or payload.get("message_id") or uuid.uuid4().hex
        emitted = datetime.now(timezone.utc).isoformat()
        trace = trace_id or uuid.uuid4().hex
        return HiveCommEnvelope(
            message_id=str(msg_id),
            module_id=str(module_id),
            event_type=str(event_type),
            payload=dict(payload),
            sequence=int(sequence),
            require_ack=bool(require_ack),
            emitted_utc=emitted,
            trace_id=trace,
            correlation_id=correlation_id,
            source=dict(source) if isinstance(source, dict) else None,
        )

    def to_dict(self) -> Dict[str, Any]:
        # Keep legacy keys stable.
        payload: Dict[str, Any] = {
            "schemaName": self.schema_name,
            "schemaVersion": self.schema_version,
            "kind": self.kind,
            "topic": self.event_type,
            "message_id": self.message_id,
            "module_id": self.module_id,
            "event_type": self.event_type,
            "eventType": self.event_type,
            "payload": self.payload,
            "sequence": self.sequence,
            "require_ack": self.require_ack,
            "emitted_utc": self.emitted_utc,
            "emittedUtc": self.emitted_utc,
            "trace_id": self.trace_id,
            "traceId": self.trace_id,
            "correlation_id": self.correlation_id,
            "correlationId": self.correlation_id,
        }

        if self.source is not None:
            payload["source"] = self.source
        return payload
