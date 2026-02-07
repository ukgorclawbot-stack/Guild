import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class MaelstromIpcClient:
    """File-based IPC shim for Project Maelstrom contracts."""

    def __init__(self, ipc_root: Path | str = "artifacts/ipc") -> None:
        self.ipc_root = Path(ipc_root)

    def send_command_batch(self, commands: List[Dict[str, Any]]) -> Path:
        payload = self.build_command_batch(commands)
        return self._write_contract("commands", payload, suffix="command")

    def build_command_batch(self, commands: List[Dict[str, Any]]) -> Dict[str, Any]:
        return {
            "schemaName": "CommandBatch",
            "schemaVersion": "1.0.0",
            "issuedUtc": datetime.now(timezone.utc).isoformat(),
            "commands": commands,
        }

    def send_event_envelope(
        self,
        event_type: str,
        payload: Dict[str, Any],
        source_service: str = "merlin",
        source_component: str = "session_builder",
        correlation_id: Optional[str] = None,
        severity: str = "info",
        instance_id: Optional[str] = None,
        plugin: Optional[str] = None,
    ) -> Path:
        envelope = self.build_event_envelope(
            event_type=event_type,
            payload=payload,
            source_service=source_service,
            source_component=source_component,
            correlation_id=correlation_id,
            severity=severity,
            instance_id=instance_id,
            plugin=plugin,
        )
        return self._write_contract("events", envelope, suffix="event")

    def build_event_envelope(
        self,
        event_type: str,
        payload: Dict[str, Any],
        source_service: str,
        source_component: str,
        correlation_id: Optional[str],
        severity: str,
        instance_id: Optional[str],
        plugin: Optional[str],
    ) -> Dict[str, Any]:
        source: Dict[str, Any] = {
            "service": source_service,
            "component": source_component,
        }
        if instance_id:
            source["instanceId"] = instance_id
        if plugin:
            source["plugin"] = plugin
        emitted = datetime.now(timezone.utc).isoformat()
        trace_id = uuid.uuid4().hex
        message_id = uuid.uuid4().hex
        envelope: Dict[str, Any] = {
            "schemaName": "EventEnvelope",
            "schemaVersion": "1.0.0",
            "kind": "event",
            "topic": event_type,
            "message_id": message_id,
            "event_type": event_type,
            "emitted_utc": emitted,
            "trace_id": trace_id,
            "eventType": event_type,
            "emittedUtc": emitted,
            "traceId": trace_id,
            "source": source,
            "payload": payload,
        }
        if correlation_id:
            envelope["correlationId"] = correlation_id
            envelope["correlation_id"] = correlation_id
        if severity:
            envelope["severity"] = severity
        return envelope

    def latest_snapshot(self) -> Optional[Dict[str, Any]]:
        snapshots_dir = self.ipc_root / "snapshots" / "outbox"
        if not snapshots_dir.exists():
            return None
        files = sorted(snapshots_dir.glob("*.json"), key=lambda p: p.stat().st_mtime)
        if not files:
            return None
        try:
            return json.loads(files[-1].read_text(encoding="utf-8"))
        except Exception:
            return None

    def _write_contract(
        self, channel: str, payload: Dict[str, Any], suffix: str
    ) -> Path:
        channel_root = self.ipc_root / channel
        inbox = channel_root / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        temp_path = inbox / f"{stamp}_{suffix}.tmp"
        final_path = inbox / f"{stamp}_{suffix}.json"
        temp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temp_path.replace(final_path)
        return final_path
