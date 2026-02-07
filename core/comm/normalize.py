from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_str(raw: Dict[str, Any], *keys: str) -> Optional[str]:
    for key in keys:
        value = raw.get(key)
        if value is None:
            continue
        if isinstance(value, str) and value.strip():
            return value
        try:
            text = str(value)
        except Exception:
            continue
        if text.strip():
            return text
    return None


def _get_int(raw: Dict[str, Any], *keys: str) -> Optional[int]:
    for key in keys:
        value = raw.get(key)
        if value is None:
            continue
        try:
            return int(value)
        except Exception:
            continue
    return None


def _get_bool(raw: Dict[str, Any], *keys: str) -> Optional[bool]:
    for key in keys:
        if key not in raw:
            continue
        value = raw.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"1", "true", "yes", "on"}:
                return True
            if lowered in {"0", "false", "no", "off"}:
                return False
        try:
            return bool(value)
        except Exception:
            continue
    return None


def normalize_comm_envelope(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize an envelope dict into the AAS universal shape.

    Input may be any of:
    - legacy EventEnvelope dicts (camelCase only)
    - modern EventEnvelope dicts (camelCase + universal snake_case)
    - HiveCommEnvelope dicts

    Output:
    - contains the universal keys (`kind`, `topic`, `message_id`, `emitted_utc`,
      `trace_id`, `correlation_id`, `payload`)
    - preserves existing keys and adds compatibility aliases when missing
    """

    out: Dict[str, Any] = dict(raw)

    schema_name = _get_str(out, "schemaName", "schema_name") or "AASCommEnvelope"
    schema_version = _get_str(out, "schemaVersion", "schema_version") or "1.0.0"

    # Event type / topic
    event_type = _get_str(out, "event_type", "eventType", "topic")
    if not event_type:
        event_type = "unknown"

    kind = _get_str(out, "kind")
    if not kind:
        kind = "event" if event_type else "message"

    topic = _get_str(out, "topic") or event_type

    emitted_utc = _get_str(out, "emitted_utc", "emittedUtc", "timestamp") or _iso_now()
    trace_id = _get_str(out, "trace_id", "traceId") or uuid.uuid4().hex
    message_id = (
        _get_str(out, "message_id", "messageId") or trace_id or uuid.uuid4().hex
    )
    correlation_id = _get_str(out, "correlation_id", "correlationId")

    payload = out.get("payload")
    if not isinstance(payload, dict):
        payload = {}
        out["payload"] = payload

    # Hive reliability fields (if present)
    module_id = _get_str(out, "module_id", "moduleId")
    sequence = _get_int(out, "sequence")
    require_ack = _get_bool(out, "require_ack", "requireAck")
    if require_ack is None and isinstance(payload, dict):
        require_ack = _get_bool(payload, "require_ack", "requireAck")

    # Universal keys
    out["schemaName"] = schema_name
    out["schemaVersion"] = schema_version
    out["kind"] = kind
    out["topic"] = topic
    out["message_id"] = message_id
    out["emitted_utc"] = emitted_utc
    out["trace_id"] = trace_id
    out["correlation_id"] = correlation_id
    out["event_type"] = event_type

    # Compatibility aliases
    out.setdefault("eventType", event_type)
    out.setdefault("emittedUtc", emitted_utc)
    out.setdefault("traceId", trace_id)
    if correlation_id is not None:
        out.setdefault("correlationId", correlation_id)

    if module_id is not None:
        out["module_id"] = module_id
    if sequence is not None:
        out["sequence"] = sequence
    if require_ack is not None:
        out["require_ack"] = require_ack

    return out


def envelope_topic_and_id(raw: Dict[str, Any]) -> Tuple[str, str]:
    normalized = normalize_comm_envelope(raw)
    return str(normalized.get("topic") or "unknown"), str(
        normalized.get("message_id") or ""
    )
