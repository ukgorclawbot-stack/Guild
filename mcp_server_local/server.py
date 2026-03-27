"""Local MCP server (stdio by default) for AAS development."""

import os
import psutil
import json
from pathlib import Path
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("AAS Local MCP", json_response=True)


@mcp.tool()
def get_system_load() -> dict:
    """Get current system CPU and memory usage."""
    return {
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "memory_percent": psutil.virtual_memory().percent,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@mcp.tool()
def get_api_usage() -> dict:
    """Get actual API usage and budget statistics from AAS observability."""
    stats_file = Path("artifacts/observability_stats.json")
    budget_file = Path("artifacts/budget_stats.json")
    
    results = {
        "status": "active",
        "monitoring": {},
        "budget": {}
    }

    if stats_file.exists():
        try:
            results["monitoring"] = json.loads(stats_file.read_text())
        except Exception as e:
            results["monitoring_error"] = str(e)

    if budget_file.exists():
        try:
            results["budget"] = json.loads(budget_file.read_text())
        except Exception as e:
            results["budget_error"] = str(e)
            
    return results


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


@mcp.resource("status://now")
def status_now() -> str:
    """Return a UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


@mcp.prompt()
def greeting(name: str, style: str = "friendly") -> str:
    """Generate a greeting prompt."""
    return f"Write a {style} greeting for someone named {name}."


if __name__ == "__main__":
    transport = os.getenv("MCP_TRANSPORT", "stdio").strip()
    if transport == "streamable-http":
        host = os.getenv("MCP_HOST", "127.0.0.1")
        port = int(os.getenv("MCP_PORT", "8001"))
        mcp.run(transport="streamable-http", host=host, port=port)
    else:
        mcp.run(transport="stdio")
