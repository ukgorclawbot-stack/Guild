from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from core.plugin_manifest import load_manifest
from core.plugin_sdk import command


SERVICE_DIR = "AndroidApp"


def _load_service_manifest() -> Dict[str, Any]:
    root = Path(__file__).resolve().parents[2]
    manifest = load_manifest(root / SERVICE_DIR)
    return manifest or {}


class AndroidAppAdapter:
    id = "android_app_adapter"
    name = "android_app_adapter"
    version = "0.1.0"
    capabilities = ["android_app.status", "android_app.capabilities"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    @command("android_app.status")
    def status(self) -> Dict[str, Any]:
        manifest = _load_service_manifest()
        return {
            "ok": False,
            "message": "Android app status is not available from the hub.",
            "manifest": manifest,
        }

    @command("android_app.capabilities")
    def capabilities_info(self) -> Dict[str, Any]:
        manifest = _load_service_manifest()
        return {"ok": True, "capabilities": manifest.get("capabilities", [])}


def create_plugin(hub: Optional[Any] = None) -> AndroidAppAdapter:
    return AndroidAppAdapter(hub)
