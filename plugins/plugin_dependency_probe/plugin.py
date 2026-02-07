"""Dependency probe plugin."""

from __future__ import annotations

import importlib.util
import os
import socket
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None
from loguru import logger

from core.plugin_manifest import load_manifest


class PluginDependencyProbe:
    id = "plugin_dependency_probe"
    version = "0.1.0"
    capabilities = [
        "dependency.scan",
        "dependency.verify",
        "dependency.remediate",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "dependency.scan": self.scan,
            "dependency.verify": self.verify,
            "dependency.remediate": self.remediate,
        }

    def scan(self, plugin_path: str) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        manifest = load_manifest(path)
        deps = manifest.get("dependencies", []) if manifest else []
        missing = _missing_modules(deps)
        return {"ok": True, "missing": missing, "dependencies": deps}

    def verify(self, plugin_path: str) -> Dict[str, Any]:
        path = _resolve_plugin_path(plugin_path)
        if not path:
            return {"ok": False, "error": "plugin_path not found"}
        manifest = load_manifest(path) or {}
        endpoints = _probe_interfaces(manifest)
        return {"ok": True, "endpoints": endpoints}

    def remediate(self, plugin_path: str) -> Dict[str, Any]:
        scan = self.scan(plugin_path)
        verify = self.verify(plugin_path)
        actions = []
        for name in scan.get("missing", []):
            actions.append(f"Install Python module: {name}")
        for entry in verify.get("endpoints", []):
            if not entry.get("ok"):
                actions.append(
                    f"Check endpoint {entry.get('endpoint')} availability"
                )
        return {"ok": True, "actions": actions}


def _resolve_plugin_path(plugin_path: str) -> Optional[Path]:
    if not plugin_path:
        return None
    path = Path(plugin_path)
    if path.exists():
        return path
    candidate = Path("plugins") / plugin_path
    if candidate.exists():
        return candidate
    return None


def _missing_modules(deps: List[str]) -> List[str]:
    missing = []
    for dep in deps or []:
        name = str(dep).strip()
        if not name:
            continue
        if importlib.util.find_spec(name) is None:
            missing.append(name)
    return missing


def _probe_interfaces(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    interfaces = manifest.get("interfaces", []) or []
    results = []
    for iface in interfaces:
        itype = iface.get("type")
        endpoint = iface.get("endpoint") or os.getenv(iface.get("env", ""))
        if itype == "http":
            results.append(_probe_http(endpoint))
        elif itype == "grpc":
            results.append(_probe_grpc(endpoint))
    return results


def _probe_http(endpoint: Optional[str]) -> Dict[str, Any]:
    if not endpoint:
        return {"ok": False, "error": "No endpoint", "endpoint": endpoint}
    if requests is None:
        return {
            "ok": False,
            "endpoint": endpoint,
            "error": "requests not installed",
        }
    url = endpoint.rstrip("/") + "/health"
    try:
        response = requests.get(url, timeout=2)
        return {
            "ok": response.ok,
            "endpoint": endpoint,
            "status": response.status_code,
        }
    except Exception as exc:
        return {"ok": False, "endpoint": endpoint, "error": str(exc)}


def _probe_grpc(endpoint: Optional[str]) -> Dict[str, Any]:
    if not endpoint or ":" not in endpoint:
        return {"ok": False, "error": "Invalid endpoint", "endpoint": endpoint}
    host, port_str = endpoint.split(":", 1)
    try:
        port = int(port_str)
    except ValueError:
        return {"ok": False, "error": "Invalid port", "endpoint": endpoint}
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return {"ok": True, "endpoint": endpoint}
    except Exception as exc:
        return {"ok": False, "endpoint": endpoint, "error": str(exc)}


def register(hub: Optional[Any] = None) -> PluginDependencyProbe:
    logger.debug("Dependency probe loaded")
    return PluginDependencyProbe(hub)
