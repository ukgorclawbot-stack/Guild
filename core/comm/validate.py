from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from loguru import logger


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _contracts_schema_dir() -> Path:
    return _repo_root() / "contracts" / "schema"


def _read_schema(name: str) -> Dict[str, Any]:
    path = _contracts_schema_dir() / name
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=16)
def _validator_for(schema_file: str):
    import jsonschema

    schema = _read_schema(schema_file)
    return jsonschema.Draft7Validator(schema)


def _detect_schema_file(envelope: Dict[str, Any]) -> str:
    schema_name = envelope.get("schemaName") or envelope.get("schema_name")
    if schema_name == "HiveCommEnvelope":
        return "hive-comm-envelope.v1.schema.json"
    if schema_name == "EventEnvelope":
        return "event-envelope.v1.schema.json"
    if schema_name == "AgentEnvelope":
        return "agent-envelope.v1.schema.json"
    # Fallback: base envelope.
    return "aas-comm-envelope.v1.schema.json"


def validate_envelope(
    envelope: Dict[str, Any], *, schema_file: Optional[str] = None
) -> Tuple[bool, Optional[str]]:
    """Validate an envelope dict against its contract schema.

    Returns (ok, error_message).
    """

    try:
        target = schema_file or _detect_schema_file(envelope)
        validator = _validator_for(target)
        errors = sorted(validator.iter_errors(envelope), key=lambda e: e.path)
        if not errors:
            return True, None
        first = errors[0]
        path = "/".join(str(p) for p in first.path)
        msg = (
            f"{target}: {path}: {first.message}"
            if path
            else f"{target}: {first.message}"
        )
        return False, msg
    except Exception as exc:
        return False, f"validation_failed: {exc}"


def inbound_validation_enabled() -> bool:
    return os.getenv("AAS_COMM_VALIDATE_INBOUND", "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def outbound_validation_enabled() -> bool:
    return os.getenv("AAS_COMM_VALIDATE_OUTBOUND", "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def validate_inbound_or_log(
    envelope: Dict[str, Any], *, context: str, schema_file: Optional[str] = None
) -> bool:
    if not inbound_validation_enabled():
        return True
    ok, error = validate_envelope(envelope, schema_file=schema_file)
    if ok:
        return True
    logger.warning(f"Inbound envelope rejected ({context}): {error}")
    return False


def validate_outbound_or_log(
    envelope: Dict[str, Any], *, context: str, schema_file: Optional[str] = None
) -> bool:
    if not outbound_validation_enabled():
        return True
    ok, error = validate_envelope(envelope, schema_file=schema_file)
    if ok:
        return True
    logger.warning(f"Outbound envelope blocked ({context}): {error}")
    return False
