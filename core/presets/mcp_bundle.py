"""
MCP preset bundle.

Shared helpers for MCP server status checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from core.integrations.mcp_client import MCPClient, mcp_configured


@dataclass
class MCPContext:
    client: MCPClient


def create_context(
    base_url: Optional[str] = None, timeout_s: float = 3.0
) -> MCPContext:
    return MCPContext(client=MCPClient(base_url=base_url, timeout_s=timeout_s))


def configured() -> bool:
    return mcp_configured()


def ping(context: MCPContext) -> Dict[str, Any]:
    return context.client.ping()
