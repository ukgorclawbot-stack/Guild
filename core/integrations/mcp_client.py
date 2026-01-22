from __future__ import annotations

import os
from typing import Any, Dict, Optional

from loguru import logger

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None


def _get_base_url() -> str:
    return (
        os.getenv("carto_ai_MCP_SERVER_URL")
        or os.getenv("CARTO_AI_MCP_SERVER_URL")
        or ""
    ).rstrip("/")


def _auth_headers() -> Dict[str, str]:
    token = os.getenv("MCP_AUTH_TOKEN") or os.getenv("CARTO_AI_MCP_TOKEN")
    if token:
        return {"Authorization": f"Bearer {token}"}
    api_key = os.getenv("MCP_API_KEY") or os.getenv("CARTO_AI_MCP_API_KEY")
    if api_key:
        return {"X-API-Key": api_key}
    return {}


def mcp_configured() -> bool:
    return bool(_get_base_url())


class MCPClient:
    def __init__(self, base_url: Optional[str] = None, timeout_s: float = 3.0) -> None:
        self.base_url = (base_url or _get_base_url()).rstrip("/")
        self.timeout_s = timeout_s

    def ping(self) -> Dict[str, Any]:
        if not self.base_url:
            return {"status": "unconfigured"}
        if requests is None:
            return {"status": "unavailable", "error": "requests missing"}

        headers = _auth_headers()
        candidates = [f"{self.base_url}/health", self.base_url]
        last_error = None
        for url in candidates:
            try:
                response = requests.get(url, timeout=self.timeout_s, headers=headers)
                if response.status_code < 400:
                    return {
                        "status": "ok",
                        "url": url,
                        "http_status": response.status_code,
                    }
                last_error = f"HTTP {response.status_code}"
            except Exception as exc:
                last_error = str(exc)

        if last_error:
            logger.warning(f"MCP ping failed: {last_error}")
        return {"status": "error", "url": self.base_url, "error": last_error}
