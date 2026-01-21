"""
Home automation preset bundle.

Shared helpers for MyFortress/HomeGateway controls.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from core.integrations.myfortress_client import MyFortressClient


@dataclass
class HomeAutomationContext:
    client: MyFortressClient


def create_context(
    *,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    timeout_s: float = 10.0,
) -> HomeAutomationContext:
    client = MyFortressClient(base_url=base_url, api_key=api_key, timeout_s=timeout_s)
    return HomeAutomationContext(client=client)


def get_health(context: HomeAutomationContext) -> Dict[str, Any]:
    return context.client.health()


def get_snapshot(
    context: HomeAutomationContext,
    *,
    include_home_assistant: bool = True,
    include_frigate: bool = False,
    include_frigate_cameras: bool = False,
    home_assistant_entities: Optional[list[str]] = None,
) -> Dict[str, Any]:
    return context.client.snapshot(
        include_home_assistant=include_home_assistant,
        include_frigate=include_frigate,
        include_frigate_cameras=include_frigate_cameras,
        home_assistant_entities=home_assistant_entities,
    )


def build_device_control(
    device_id: str, action: str, value: Any = None
) -> Dict[str, Any]:
    return MyFortressClient.build_device_control(device_id, action, value)


def apply_device_control(
    context: HomeAutomationContext,
    control: Dict[str, Any],
) -> Dict[str, Any]:
    return context.client.apply_device_control(control)
