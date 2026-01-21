"""
Merlin preset bundle.

Shared helpers for Merlin service interactions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from core.integrations.merlin_client import MerlinClient


@dataclass
class MerlinContext:
    client: MerlinClient


def create_context(
    *,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    timeout_s: float = 10.0,
) -> MerlinContext:
    client = MerlinClient(base_url=base_url, api_key=api_key, timeout_s=timeout_s)
    return MerlinContext(client=client)


def health(context: MerlinContext) -> Dict[str, Any]:
    return context.client.health()


def chat(
    context: MerlinContext, user_input: str, user_id: str = "default"
) -> Dict[str, Any]:
    return context.client.chat(user_input=user_input, user_id=user_id)


def list_plugins(context: MerlinContext) -> Dict[str, Any]:
    return context.client.list_plugins()


def run_plugin(
    context: MerlinContext,
    name: str,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return context.client.run_plugin(name, payload)
