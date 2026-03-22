from __future__ import annotations

import copy
import json
import math
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from loguru import logger


_REDACTED = "***REDACTED***"
_SENSITIVE_KEY = re.compile(
    r"(token|secret|password|authorization|api_key|bearer|key)", re.IGNORECASE
)
_SENSITIVE_VALUE_PATTERNS = (
    re.compile(r"(?i)^bearer\s+[a-z0-9\-._~+/]+=*$"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b", re.IGNORECASE),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
)


class IntrospectionService:
    def __init__(self, hub: Any, cache_ttl_s: float = 3.0) -> None:
        self.hub = hub
        self.cache_ttl_s = max(0.0, float(cache_ttl_s))
        self._cache_payload: Dict[str, Any] | None = None
        self._cache_at = 0.0

    def get_summary(self) -> Dict[str, Any]:
        now = time.time()
        if (
            self._cache_payload is not None
            and (now - self._cache_at) <= self.cache_ttl_s
        ):
            return copy.deepcopy(self._cache_payload)

        payload = {
            "identity": self._build_identity(),
            "services": self._build_services(),
            "plugins": self._build_plugins(),
            "contracts": self._build_contracts(),
            "state": self._build_state(),
            "config": self._build_config(),
        }
        redacted = self._redact(payload)
        self._cache_payload = redacted
        self._cache_at = now
        return copy.deepcopy(redacted)

    def _build_identity(self) -> Dict[str, Any]:
        config = getattr(self.hub, "config", None)
        return {
            "hub_class": self.hub.__class__.__name__,
            "instance_id": getattr(config, "instance_id", None) if config else None,
            "captured_at": datetime.utcnow().isoformat() + "Z",
        }

    def _build_services(self) -> Dict[str, Any]:
        services: Dict[str, Any] = {
            "task_manager": self._service_snapshot("_task_manager"),
            "guild_kernel": self._service_snapshot("_guild_kernel"),
            "guild_hive_runtime": self._service_snapshot("_guild_hive_runtime"),
            "approval_manager": self._service_snapshot("_approval_manager"),
            "plugin_manager": self._service_snapshot("_plugin_manager"),
            "module_registry": self._service_snapshot("_module_registry"),
            "local_agent": self._service_snapshot("_local_agent_manager"),
            "agent_gateway": self._service_snapshot("_agent_gateway"),
        }

        approvals = getattr(self.hub, "_approval_manager", None)
        if approvals is not None and hasattr(approvals, "list"):
            pending = self._safe_call(
                lambda: approvals.list(status="pending"), default=[]
            )
            services["approval_manager"]["pending_count"] = len(pending)

        return services

    def _service_snapshot(self, attr_name: str) -> Dict[str, Any]:
        instance = getattr(self.hub, attr_name, None)
        payload: Dict[str, Any] = {
            "loaded": instance is not None,
            "class": instance.__class__.__name__ if instance is not None else None,
        }
        if instance is None:
            return payload

        status_payload = self._safe_status(instance)
        if status_payload:
            payload["status"] = status_payload
        return payload

    def _safe_status(self, instance: Any) -> Dict[str, Any]:
        for method_name in ("get_status", "status", "health_summary"):
            method = getattr(instance, method_name, None)
            if callable(method):
                value = self._safe_call(method, default=None)
                if isinstance(value, dict):
                    return value
                if value is not None:
                    return {"value": value}
        return {}

    def _build_plugins(self) -> Dict[str, Any]:
        plugin_ids: set[str] = set()
        manager = getattr(self.hub, "_plugin_manager", None)
        if manager is not None:
            registry = getattr(manager, "_registry", None)
            if isinstance(registry, dict):
                plugin_ids.update(str(name) for name in registry.keys())

        inventory = getattr(self.hub, "_plugin_inventory", None)
        if inventory is not None and hasattr(inventory, "list_nodes"):
            nodes = self._safe_call(inventory.list_nodes, default=[])
            if isinstance(nodes, list):
                for node in nodes:
                    if not isinstance(node, dict):
                        continue
                    node_id = node.get("id") or node.get("name")
                    if node_id:
                        plugin_ids.add(str(node_id))

        runtime = getattr(self.hub, "_plugin_runtime", None)
        if runtime is not None and hasattr(runtime, "list_installed"):
            installed = self._safe_call(runtime.list_installed, default=[])
            if isinstance(installed, list):
                plugin_ids.update(str(name) for name in installed if name)

        sample = sorted(plugin_ids)[:5]
        return {
            "loaded_count": len(plugin_ids),
            "sample": sample,
        }

    def _build_contracts(self) -> Dict[str, Any]:
        registry_path = Path("contracts") / "contracts.json"
        payload: Dict[str, Any] = {
            "registry_path": "contracts/contracts.json",
            "count": 0,
            "sample": [],
        }
        if not registry_path.exists():
            payload["error"] = "missing"
            return payload

        try:
            data = json.loads(registry_path.read_text(encoding="utf-8"))
            schemas = data.get("schemas") if isinstance(data, dict) else None
            if not isinstance(schemas, list):
                return payload
            names = [
                str(item.get("name"))
                for item in schemas
                if isinstance(item, dict) and item.get("name")
            ]
            payload["count"] = len(names)
            payload["sample"] = names[:5]
            return payload
        except Exception as exc:
            payload["error"] = str(exc)
            return payload

    def _build_state(self) -> Dict[str, Any]:
        cache_at = float(getattr(self.hub, "_health_cache_at", 0.0) or 0.0)
        cache_age = round(max(0.0, time.time() - cache_at), 3) if cache_at else None
        loaded_private = [
            name
            for name, value in vars(self.hub).items()
            if name.startswith("_") and value is not None
        ]
        return {
            "health_cache_present": getattr(self.hub, "_health_cache", None)
            is not None,
            "health_cache_age_s": cache_age,
            "loaded_components": sorted(loaded_private)[:40],
            "loaded_component_count": len(loaded_private),
            "maelstrom_clients": len(getattr(self.hub, "_maelstrom_heartbeats", {})),
        }

    def _build_config(self) -> Dict[str, Any]:
        config = getattr(self.hub, "config", None)
        if config is None:
            return {}

        if hasattr(config, "model_dump"):
            dumped = self._safe_call(
                lambda: config.model_dump(mode="python"), default={}
            )
            return dumped if isinstance(dumped, dict) else {"value": str(dumped)}
        if hasattr(config, "dict"):
            dumped = self._safe_call(config.dict, default={})
            return dumped if isinstance(dumped, dict) else {"value": str(dumped)}
        if isinstance(config, dict):
            return dict(config)
        try:
            return {
                key: value
                for key, value in vars(config).items()
                if not key.startswith("_")
            }
        except Exception:
            return {"value": str(config)}

    def _safe_call(self, func: Any, default: Any) -> Any:
        try:
            return func()
        except Exception as exc:
            logger.debug(f"Introspection call failed: {exc}")
            return default

    def _redact(self, value: Any) -> Any:
        if isinstance(value, dict):
            redacted: Dict[str, Any] = {}
            for key, item in value.items():
                key_str = str(key)
                if _SENSITIVE_KEY.search(key_str):
                    redacted[key_str] = _REDACTED
                else:
                    redacted[key_str] = self._redact(item)
            return redacted

        if isinstance(value, list):
            return [self._redact(item) for item in value]

        if isinstance(value, tuple):
            return [self._redact(item) for item in value]

        if isinstance(value, str):
            if self._looks_sensitive_value(value):
                return _REDACTED
            return value

        if isinstance(value, (bool, int, float)) or value is None:
            return value

        if isinstance(value, Path):
            return str(value)

        return f"<{value.__class__.__name__}>"

    def _looks_sensitive_value(self, value: str) -> bool:
        text = value.strip()
        if not text:
            return False
        for pattern in _SENSITIVE_VALUE_PATTERNS:
            if pattern.search(text):
                return True
        return self._looks_high_entropy(text)

    def _looks_high_entropy(self, value: str) -> bool:
        if len(value) < 32 or " " in value:
            return False
        if not re.search(r"[A-Za-z]", value) or not re.search(r"[0-9]", value):
            return False
        alphabet = set(value)
        if len(alphabet) < 10:
            return False
        length = float(len(value))
        entropy = -sum(
            (count / length) * math.log2(count / length)
            for count in (value.count(char) for char in alphabet)
            if count
        )
        return entropy >= 3.5
