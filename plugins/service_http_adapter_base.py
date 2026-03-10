from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Sequence
import os

import requests

from core.plugin_manifest import load_manifest


class ServiceHttpAdapterBase:
    service_dir: str = ""
    env_endpoint: str = ""
    default_http_endpoint: Optional[str] = None

    health_paths: Sequence[str] = ("/health", "/status")
    info_paths: Sequence[str] = ("/info", "/system/info")

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def _load_service_manifest(self) -> Dict[str, Any]:
        root = Path(__file__).resolve().parents[1]
        manifest = load_manifest(root / self.service_dir)
        return manifest or {}

    def _resolve_http_endpoint(self, manifest: Dict[str, Any]) -> Optional[str]:
        endpoint = os.getenv(self.env_endpoint)
        if endpoint:
            return endpoint
        for iface in manifest.get("interfaces", []) or []:
            if iface.get("type") == "http" and iface.get("endpoint"):
                return iface.get("endpoint")
        return self.default_http_endpoint

    def _probe_http(self, endpoint: Optional[str], path: str) -> Dict[str, Any]:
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

    def _probe_paths(self, endpoint: Optional[str], paths: Sequence[str]) -> Dict[str, Any]:
        result: Dict[str, Any] = {"ok": False, "error": "No paths configured"}
        for path in paths:
            result = self._probe_http(endpoint, path)
            if result.get("ok"):
                break
        result["endpoint"] = endpoint
        return result

    def health_result(self) -> Dict[str, Any]:
        manifest = self._load_service_manifest()
        endpoint = self._resolve_http_endpoint(manifest)
        return self._probe_paths(endpoint, self.health_paths)

    def info_result(self) -> Dict[str, Any]:
        manifest = self._load_service_manifest()
        endpoint = self._resolve_http_endpoint(manifest)
        return self._probe_paths(endpoint, self.info_paths)

    def capabilities_result(self) -> Dict[str, Any]:
        manifest = self._load_service_manifest()
        return {"ok": True, "capabilities": manifest.get("capabilities", [])}
