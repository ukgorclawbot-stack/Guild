from __future__ import annotations

import asyncio
import json
import os
import base64
from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, List, Optional


try:
    import aiohttp  # type: ignore
except Exception:  # pragma: no cover
    aiohttp = None


@dataclass
class OpenCodeHTTPError(RuntimeError):
    status: int
    url: str
    body: str = ""

    def __str__(self) -> str:
        suffix = f" body={self.body[:800]}" if self.body else ""
        return f"OpenCode HTTP {self.status} for {self.url}{suffix}"


class OpenCodeClient:
    """Minimal OpenCode HTTP/SSE client.

    This is intentionally small and dependency-light. It uses aiohttp when
    available and raises at runtime when missing.
    """

    def __init__(
        self,
        base_url: str,
        *,
        directory: Optional[str] = None,
        timeout_s: float = 120.0,
    ) -> None:
        if aiohttp is None:
            raise RuntimeError(
                "aiohttp is required for OpenCode HTTP client (pip install aiohttp)"
            )
        # Keep a non-Optional reference for type checkers.
        import aiohttp as aiohttp_mod  # type: ignore

        self._aiohttp: Any = aiohttp_mod
        self.base_url = base_url.rstrip("/")
        self.directory = directory
        self.timeout_s = float(timeout_s)

    @staticmethod
    def _resolve_basic_auth() -> Optional[str]:
        password = (
            os.getenv("AAS_OPENCODE_SERVER_PASSWORD")
            or os.getenv("OPENCODE_SERVER_PASSWORD")
            or ""
        ).strip()
        if not password:
            return None
        username = (
            os.getenv("AAS_OPENCODE_SERVER_USERNAME")
            or os.getenv("OPENCODE_SERVER_USERNAME")
            or "opencode"
        ).strip() or "opencode"
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode(
            "ascii"
        )
        return f"Basic {token}"

    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {
            "Accept": "application/json",
        }
        auth = self._resolve_basic_auth()
        if auth:
            headers["Authorization"] = auth
        if self.directory:
            # Mirrors the JS SDK: directory is conveyed via header.
            headers["x-opencode-directory"] = self.directory
        return headers

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
        accept: Optional[str] = None,
    ) -> Any:
        url = self.base_url + path
        headers = self._headers()
        if accept:
            headers["Accept"] = accept

        timeout = self._aiohttp.ClientTimeout(total=timeout_s or self.timeout_s)
        async with self._aiohttp.ClientSession(timeout=timeout) as session:
            async with session.request(
                method,
                url,
                headers=headers,
                json=json_body,
            ) as resp:
                if resp.status in (204,):
                    return None
                text = await resp.text()
                if resp.status < 200 or resp.status >= 300:
                    raise OpenCodeHTTPError(status=int(resp.status), url=url, body=text)
                if not text.strip():
                    return {}
                try:
                    return json.loads(text)
                except Exception:
                    return {"raw": text}

    async def health(self) -> Dict[str, Any]:
        data = await self._request_json("GET", "/global/health", timeout_s=2.0)
        return data if isinstance(data, dict) else {"data": data}

    async def create_session(
        self,
        *,
        title: Optional[str] = None,
        parent_id: Optional[str] = None,
        permission: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {}
        if parent_id:
            payload["parentID"] = parent_id
        if title:
            payload["title"] = title
        if permission is not None:
            payload["permission"] = permission
        data = await self._request_json("POST", "/session", json_body=payload)
        if not isinstance(data, dict):
            raise RuntimeError(f"Unexpected session create response: {type(data)}")
        return data

    async def send_message(
        self,
        session_id: str,
        *,
        text: str,
        system: Optional[str] = None,
        agent: Optional[str] = None,
        model: Optional[Dict[str, str]] = None,
        tools: Optional[Dict[str, bool]] = None,
        variant: Optional[str] = None,
        message_id: Optional[str] = None,
        no_reply: Optional[bool] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "parts": [{"type": "text", "text": text}],
        }
        if system:
            payload["system"] = system
        if agent:
            payload["agent"] = agent
        if model:
            payload["model"] = model
        if tools is not None:
            payload["tools"] = tools
        if variant:
            payload["variant"] = variant
        if message_id:
            payload["messageID"] = message_id
        if no_reply is not None:
            payload["noReply"] = bool(no_reply)

        data = await self._request_json(
            "POST", f"/session/{session_id}/message", json_body=payload
        )
        if not isinstance(data, dict):
            raise RuntimeError(f"Unexpected send_message response: {type(data)}")
        return data

    async def execute_command(
        self,
        session_id: str,
        *,
        command: str,
        arguments: str,
        agent: Optional[str] = None,
        model: Optional[str] = None,
        variant: Optional[str] = None,
        message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "command": command,
            "arguments": arguments,
        }
        if agent:
            payload["agent"] = agent
        if model:
            payload["model"] = model
        if variant:
            payload["variant"] = variant
        if message_id:
            payload["messageID"] = message_id

        data = await self._request_json(
            "POST", f"/session/{session_id}/command", json_body=payload
        )
        if not isinstance(data, dict):
            raise RuntimeError(f"Unexpected execute_command response: {type(data)}")
        return data

    async def prompt_async(
        self,
        session_id: str,
        *,
        text: str,
        system: Optional[str] = None,
        agent: Optional[str] = None,
        model: Optional[Dict[str, str]] = None,
        tools: Optional[Dict[str, bool]] = None,
        variant: Optional[str] = None,
        message_id: Optional[str] = None,
        no_reply: Optional[bool] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "parts": [{"type": "text", "text": text}],
        }
        if system:
            payload["system"] = system
        if agent:
            payload["agent"] = agent
        if model:
            payload["model"] = model
        if tools is not None:
            payload["tools"] = tools
        if variant:
            payload["variant"] = variant
        if message_id:
            payload["messageID"] = message_id
        if no_reply is not None:
            payload["noReply"] = bool(no_reply)

        await self._request_json(
            "POST",
            f"/session/{session_id}/prompt_async",
            json_body=payload,
            timeout_s=self.timeout_s,
        )

    @staticmethod
    def extract_text(message_response: Dict[str, Any]) -> str:
        parts = message_response.get("parts")
        if not isinstance(parts, list):
            return ""
        out: List[str] = []
        for part in parts:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "text":
                text = part.get("text")
                if isinstance(text, str) and text:
                    out.append(text)
        return "".join(out).strip()

    async def iter_events(self) -> AsyncIterator[Dict[str, Any]]:
        """Iterate global events via SSE.

        Each yielded item is a parsed JSON object emitted by the server.
        """

        url = self.base_url + "/global/event"
        headers = self._headers()
        headers["Accept"] = "text/event-stream"

        timeout = self._aiohttp.ClientTimeout(
            total=None, sock_read=None, sock_connect=10
        )
        async with self._aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, headers=headers) as resp:
                if resp.status < 200 or resp.status >= 300:
                    raise OpenCodeHTTPError(
                        status=int(resp.status), url=url, body=await resp.text()
                    )

                buffer = ""
                async for chunk in resp.content.iter_chunked(2048):
                    try:
                        buffer += chunk.decode("utf-8", errors="replace").replace(
                            "\r\n", "\n"
                        )
                    except Exception:
                        continue
                    while "\n\n" in buffer:
                        frame, buffer = buffer.split("\n\n", 1)
                        data_lines = []
                        for line in frame.splitlines():
                            if line.startswith("data:"):
                                data_lines.append(line[5:].lstrip())
                        if not data_lines:
                            continue
                        payload = "\n".join(data_lines).strip()
                        if not payload:
                            continue
                        try:
                            obj = json.loads(payload)
                        except Exception:
                            obj = {"raw": payload}
                        if isinstance(obj, dict):
                            yield obj
                        else:
                            yield {"data": obj}

    async def wait_for_session_idle(
        self,
        session_id: str,
        *,
        timeout_s: float = 120.0,
    ) -> bool:
        """Wait for a `session.idle` event for a given session."""

        loop = asyncio.get_running_loop()
        deadline = loop.time() + float(timeout_s)
        async for ev in self.iter_events():
            payload = ev.get("payload") if isinstance(ev, dict) else None
            if isinstance(payload, dict) and payload.get("type") == "session.idle":
                props = payload.get("properties")
                if isinstance(props, dict) and props.get("sessionID") == session_id:
                    return True
            if loop.time() >= deadline:
                return False
        return False
