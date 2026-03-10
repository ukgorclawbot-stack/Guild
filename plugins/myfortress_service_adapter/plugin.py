from __future__ import annotations

from typing import Any, Dict, Optional
from core.plugin_sdk import command
from plugins.service_http_adapter_base import ServiceHttpAdapterBase


class MyFortressServiceAdapter(ServiceHttpAdapterBase):
    id = "myfortress_service_adapter"
    name = "myfortress_service_adapter"
    version = "0.1.0"
    capabilities = ["myfortress.health", "myfortress.info", "myfortress.capabilities"]
    service_dir = "MyFortress"
    env_endpoint = "AAS_MYFORTRESS_URL"
    default_http_endpoint = "http://localhost:8080"
    health_paths = ("/health", "/status")
    info_paths = ("/system/info", "/info")

    @command("myfortress.health")
    def health(self) -> Dict[str, Any]:
        return self.health_result()

    @command("myfortress.info")
    def info(self) -> Dict[str, Any]:
        return self.info_result()

    @command("myfortress.capabilities")
    def capabilities_info(self) -> Dict[str, Any]:
        return self.capabilities_result()


def create_plugin(hub: Optional[Any] = None) -> MyFortressServiceAdapter:
    return MyFortressServiceAdapter(hub)
