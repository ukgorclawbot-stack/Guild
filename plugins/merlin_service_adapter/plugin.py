from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import os

import requests

from core.plugin_manifest import load_manifest
from core.plugin_sdk import command


SERVICE_DIR = "Merlin"
SERVICE_NAME = "merlin"
ENV_ENDPOINT = "AAS_MERLIN_URL"
DEFAULT_HTTP_ENDPOINT = "http://localhost:8001"


def _load_service_manifest() -> Dict[str, Any]:
    root = Path(__file__).resolve().parents[2]
    manifest = load_manifest(root / SERVICE_DIR)
    return manifest or {}


def _resolve_http_endpoint(manifest: Dict[str, Any]) -> Optional[str]:
    endpoint = os.getenv(ENV_ENDPOINT)
    if endpoint:
        return endpoint
    for iface in manifest.get("interfaces", []) or []:
        if iface.get("type") == "http" and iface.get("endpoint"):
            return iface.get("endpoint")
    return DEFAULT_HTTP_ENDPOINT


def _probe_http(endpoint: Optional[str], path: str) -> Dict[str, Any]:
    if not endpoint:
        return {"ok": False, "error": "No endpoint configured"}
    url = f"{endpoint.rstrip('/')}{path}"
    try:
        response = requests.get(url, timeout=2)
        payload: Dict[str, Any] = {"status": response.status_code}
        if response.headers.get("content-type", "").startswith("application/json"):
            payload["data"] = response.json()
        else:
            payload["data"] = response.text[:200]
        payload["ok"] = response.ok
        return payload
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


class MerlinServiceAdapter:
    id = "merlin_service_adapter"
    name = "merlin_service_adapter"
    version = "0.1.0"
    capabilities = ["merlin.health", "merlin.info", "merlin.capabilities"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    @command("merlin.health")
    def health(self) -> Dict[str, Any]:
        manifest = _load_service_manifest()
        endpoint = _resolve_http_endpoint(manifest)
        result = _probe_http(endpoint, "/health")
        if not result.get("ok"):
            result = _probe_http(endpoint, "/status")
        result["endpoint"] = endpoint
        return result

    @command("merlin.info")
    def info(self) -> Dict[str, Any]:
        manifest = _load_service_manifest()
        endpoint = _resolve_http_endpoint(manifest)
        result = _probe_http(endpoint, "/info")
        if not result.get("ok"):
            result = _probe_http(endpoint, "/system/info")
        result["endpoint"] = endpoint
        return result

    @command("merlin.capabilities")
    def capabilities_info(self) -> Dict[str, Any]:
        manifest = _load_service_manifest()
        return {"ok": True, "capabilities": manifest.get("capabilities", [])}


def create_plugin(hub: Optional[Any] = None) -> MerlinServiceAdapter:
    return MerlinServiceAdapter(hub)
