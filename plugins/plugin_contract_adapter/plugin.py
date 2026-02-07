"""Contract adapter for payload validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger


class PluginContractAdapter:
    id = "plugin_contract_adapter"
    version = "0.1.0"
    capabilities = ["contract.wrap", "contract.validate", "contract.report"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "contract.wrap": self.wrap,
            "contract.validate": self.validate,
            "contract.report": self.report,
        }

    def wrap(
        self,
        payload: Any,
        schema_id: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        result = self.validate(payload, schema_id=schema_id, schema=schema)
        if not result.get("ok"):
            return result
        return {"ok": True, "normalized": payload}

    def validate(
        self,
        payload: Any,
        schema_id: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        target = schema or _load_schema(schema_id)
        if target is None:
            return {"ok": False, "error": "schema not found"}
        errors = _validate_schema(target, payload)
        return {"ok": not errors, "errors": errors}

    def report(
        self,
        payload: Any,
        schema_id: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        result = self.validate(payload, schema_id=schema_id, schema=schema)
        if result.get("ok"):
            return {"ok": True, "message": "payload valid"}
        return result


def _load_schema(schema_id: Optional[str]) -> Optional[Dict[str, Any]]:
    if not schema_id:
        return None
    schema_path = Path(schema_id)
    if not schema_path.exists():
        schema_path = Path("contracts/schema") / schema_id
    if not schema_path.exists():
        return None
    return json.loads(schema_path.read_text(encoding="utf-8"))


def _validate_schema(schema: Dict[str, Any], payload: Any) -> list[str]:
    try:
        import jsonschema
    except ImportError:
        return ["jsonschema not installed"]
    try:
        jsonschema.validate(instance=payload, schema=schema)
        return []
    except jsonschema.ValidationError as exc:
        return [str(exc)]


def register(hub: Optional[Any] = None) -> PluginContractAdapter:
    logger.debug("Contract adapter loaded")
    return PluginContractAdapter(hub)
