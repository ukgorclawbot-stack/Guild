from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import os
import socket

from core.plugin_manifest import load_manifest
from core.plugin_sdk import command


SERVICE_DIR = "Maelstrom"
ENV_ENDPOINT = "AAS_MAELSTROM_GRPC"
DEFAULT_GRPC_ENDPOINT = "localhost:50051"


def _load_service_manifest() -> Dict[str, Any]:
    root = Path(__file__).resolve().parents[2]
    manifest = load_manifest(root / SERVICE_DIR)
    return manifest or {}


def _resolve_grpc_endpoint(manifest: Dict[str, Any]) -> str:
    endpoint = os.getenv(ENV_ENDPOINT)
    if endpoint:
        return endpoint
    for iface in manifest.get("interfaces", []) or []:
        if iface.get("type") == "grpc" and iface.get("endpoint"):
            return iface.get("endpoint")
    return DEFAULT_GRPC_ENDPOINT


def _probe_grpc(endpoint: str) -> Dict[str, Any]:
    if not endpoint:
        return {"ok": False, "error": "No endpoint configured"}
    if ":" not in endpoint:
        return {"ok": False, "error": "Invalid endpoint"}
    host, port_str = endpoint.split(":", 1)
    try:
        port = int(port_str)
    except ValueError:
        return {"ok": False, "error": "Invalid port"}
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return {"ok": True, "endpoint": endpoint}
    except Exception as exc:
        return {"ok": False, "endpoint": endpoint, "error": str(exc)}


class MaelstromServiceAdapter:
    id = "maelstrom_service_adapter"
    name = "maelstrom_service_adapter"
    version = "0.1.0"
    capabilities = ["maelstrom.health", "maelstrom.capabilities"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    @command("maelstrom.health")
    def health(self) -> Dict[str, Any]:
        manifest = _load_service_manifest()
        endpoint = _resolve_grpc_endpoint(manifest)
        return _probe_grpc(endpoint)

    @command("maelstrom.capabilities")
    def capabilities_info(self) -> Dict[str, Any]:
        manifest = _load_service_manifest()
        return {"ok": True, "capabilities": manifest.get("capabilities", [])}


def create_plugin(hub: Optional[Any] = None) -> MaelstromServiceAdapter:
    return MaelstromServiceAdapter(hub)
