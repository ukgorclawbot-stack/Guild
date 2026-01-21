from __future__ import annotations

import os
from typing import Any, Dict, Optional

import requests

try:
    from tenacity import retry, stop_after_attempt, wait_exponential_jitter
except ImportError:  # pragma: no cover - optional resilience
    retry = None


class MerlinClient:
    """HTTP client shim for Merlin service."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: float = 10.0,
    ) -> None:
        self.base_url = (
            base_url or os.getenv("MERLIN_API_URL") or "http://127.0.0.1:8001"
        ).rstrip("/")
        self.api_key = api_key or os.getenv("MERLIN_API_KEY")
        self.timeout_s = timeout_s

    def _headers(self) -> Dict[str, str]:
        headers = {}
        if self.api_key:
            headers["X-Merlin-Key"] = self.api_key
        return headers

    def health(self) -> Dict[str, Any]:
        return self._get("/health")

    def chat(self, user_input: str, user_id: str = "default") -> Dict[str, Any]:
        payload = {"user_input": user_input, "user_id": user_id}
        return self._post("/merlin/chat", payload)

    def list_plugins(self) -> Dict[str, Any]:
        return self._get("/merlin/plugins")

    def run_plugin(
        self, name: str, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return self._post(f"/merlin/plugin/{name}", payload or {})

    def _get(self, path: str) -> Dict[str, Any]:
        try:
            resp = requests.get(
                f"{self.base_url}{path}",
                headers=self._headers(),
                timeout=self.timeout_s,
            )
            resp.raise_for_status()
            return {"success": True, "data": resp.json()}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            resp = requests.post(
                f"{self.base_url}{path}",
                json=payload,
                headers=self._headers(),
                timeout=self.timeout_s,
            )
            resp.raise_for_status()
            return {"success": True, "data": resp.json()}
        except Exception as exc:
            return {"success": False, "error": str(exc)}


if retry:
    MerlinClient._get = retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=0.2, max=2.0),
        reraise=True,
    )(MerlinClient._get)
    MerlinClient._post = retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=0.2, max=2.0),
        reraise=True,
    )(MerlinClient._post)
