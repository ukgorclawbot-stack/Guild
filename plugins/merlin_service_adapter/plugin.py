from __future__ import annotations

from typing import Any, Dict, Optional
from core.plugin_sdk import command
from plugins.service_http_adapter_base import ServiceHttpAdapterBase


class MerlinServiceAdapter(ServiceHttpAdapterBase):
    id = "merlin_service_adapter"
    name = "merlin_service_adapter"
    version = "0.1.0"
    capabilities = ["merlin.health", "merlin.info", "merlin.capabilities"]
    service_dir = "Merlin"
    env_endpoint = "AAS_MERLIN_URL"
    default_http_endpoint = "http://localhost:8001"
    health_paths = ("/health", "/status")
    info_paths = ("/info", "/system/info")

    @command("merlin.health")
    def health(self) -> Dict[str, Any]:
        return self.health_result()

    @command("merlin.info")
    def info(self) -> Dict[str, Any]:
        return self.info_result()

    @command("merlin.capabilities")
    def capabilities_info(self) -> Dict[str, Any]:
        return self.capabilities_result()


def create_plugin(hub: Optional[Any] = None) -> MerlinServiceAdapter:
    return MerlinServiceAdapter(hub)
