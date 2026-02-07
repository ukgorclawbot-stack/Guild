"""LM Studio control plugin with local agent proxy support."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import requests
from loguru import logger

from core.lm_studio_client import LMStudioClient


class LMStudioControlPlugin:
    id = "lm_studio_control"
    version = "0.1.0"
    capabilities = [
        "lmstudio.status",
        "lmstudio.models",
        "lmstudio.models.load",
        "lmstudio.models.unload",
        "lmstudio.models.download",
        "lmstudio.models.download.status",
        "lmstudio.chat",
        "lmstudio.openai.responses",
        "lmstudio.anthropic.messages",
        "lmstudio.proxy",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self._client = LMStudioClient()

    def commands(self) -> Dict[str, Any]:
        return {
            "lmstudio.status": self.status,
            "lmstudio.models": self.list_models,
            "lmstudio.models.load": self.load_model,
            "lmstudio.models.unload": self.unload_model,
            "lmstudio.models.download": self.download_model,
            "lmstudio.models.download.status": self.download_status,
            "lmstudio.chat": self.chat,
            "lmstudio.openai.responses": self.openai_responses,
            "lmstudio.anthropic.messages": self.anthropic_messages,
            "lmstudio.proxy": self.proxy,
        }

    def status(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        direct_available = self._client.is_available()
        local_agent = self._local_agent_status(payload)
        return {
            "ok": True,
            "direct_available": direct_available,
            "direct_base_url": self._client.base_url,
            "local_agent": local_agent,
        }

    def list_models(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        mode = self._resolve_mode(payload)
        if mode == "local_agent":
            ok, data = self._local_agent_request(
                "/lmstudio/models",
                method="GET",
                payload=None,
                timeout=5,
                context=payload,
            )
            return {"ok": ok, "provider": "local_agent", "data": data}
        models = self._client.list_models()
        return {"ok": True, "provider": "direct", "data": models}

    def load_model(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._lmstudio_model_action("/lmstudio/models/load", payload)

    def unload_model(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._lmstudio_model_action("/lmstudio/models/unload", payload)

    def download_model(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return self._lmstudio_model_action("/lmstudio/models/download", payload)

    def download_status(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload = payload or {}
        mode = self._resolve_mode(payload)
        if mode == "local_agent":
            ok, data = self._local_agent_request(
                "/lmstudio/models/download/status",
                method="GET",
                payload=None,
                timeout=5,
                context=payload,
            )
            return {"ok": ok, "provider": "local_agent", "data": data}
        return {"ok": False, "error": "download status only via local_agent"}

    def chat(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        if payload.get("stream"):
            return {
                "ok": False,
                "error": "streaming not supported; use lmstudio.proxy via local_agent",
            }
        messages = payload.get("messages")
        prompt = payload.get("prompt") or payload.get("text")
        if not messages and prompt:
            messages = [{"role": "user", "content": str(prompt)}]
        if not messages:
            return {"ok": False, "error": "messages or prompt required"}

        model = payload.get("model")
        temperature = float(payload.get("temperature", 0.2))
        max_tokens = int(payload.get("max_tokens", 256))
        mode = self._resolve_mode(payload)

        if mode == "local_agent":
            body = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            }
            ok, data = self._local_agent_request(
                "/lmstudio/openai/chat-completions",
                method="POST",
                payload=body,
                timeout=60,
                context=payload,
            )
            if not ok:
                return {"ok": False, "error": data}
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            return {"ok": True, "provider": "local_agent", "content": content}

        result = self._client.chat(
            messages, model=model, temperature=temperature, max_tokens=max_tokens
        )
        return {
            "ok": bool(result.get("content")),
            "provider": "direct",
            **result,
        }

    def openai_responses(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload = payload or {}
        if payload.get("stream"):
            return {
                "ok": False,
                "error": "streaming not supported; use lmstudio.proxy via local_agent",
            }
        mode = self._resolve_mode(payload)
        if mode != "local_agent":
            return {"ok": False, "error": "responses only via local_agent"}
        body = self._sanitize_payload(payload)
        ok, data = self._local_agent_request(
            "/lmstudio/openai/responses",
            method="POST",
            payload=body,
            timeout=60,
            context=payload,
        )
        return {"ok": ok, "provider": "local_agent", "data": data}

    def anthropic_messages(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload = payload or {}
        if payload.get("stream"):
            return {
                "ok": False,
                "error": "streaming not supported; use lmstudio.proxy via local_agent",
            }
        mode = self._resolve_mode(payload)
        if mode != "local_agent":
            return {"ok": False, "error": "anthropic messages only via local_agent"}
        body = self._sanitize_payload(payload)
        ok, data = self._local_agent_request(
            "/lmstudio/anthropic/messages",
            method="POST",
            payload=body,
            timeout=60,
            context=payload,
        )
        return {"ok": ok, "provider": "local_agent", "data": data}

    def proxy(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        mode = self._resolve_mode(payload)
        if mode != "local_agent":
            return {"ok": False, "error": "proxy only via local_agent"}
        if payload.get("stream"):
            return {
                "ok": False,
                "error": "streaming not supported; use web /integrations/lmstudio/proxy/stream",
            }
        body = self._sanitize_payload(payload)
        ok, data = self._local_agent_request(
            "/lmstudio/proxy",
            method="POST",
            payload=body,
            timeout=60,
            context=payload,
        )
        return {"ok": ok, "provider": "local_agent", "data": data}

    def _lmstudio_model_action(
        self, path: str, payload: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        payload = payload or {}
        mode = self._resolve_mode(payload)
        if mode == "local_agent":
            body = self._sanitize_payload(payload)
            ok, data = self._local_agent_request(
                path, method="POST", payload=body, timeout=60, context=payload
            )
            return {"ok": ok, "provider": "local_agent", "data": data}
        return {"ok": False, "error": "model actions only via local_agent"}

    def _resolve_mode(self, payload: Dict[str, Any]) -> str:
        requested = str(payload.get("via") or "auto").lower()
        if requested in {"local_agent", "local-agent"}:
            return "local_agent"
        if requested in {"direct", "lm_studio", "lmstudio"}:
            return "direct"
        return "local_agent" if self._local_agent_available(payload) else "direct"

    def _local_agent_status(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.hub or not hasattr(self.hub, "local_agent"):
            return {"available": False}
        try:
            return self.hub.local_agent.status(
                host=payload.get("local_agent_host"),
                port=payload.get("local_agent_port"),
                token=payload.get("local_agent_token"),
                check_http=True,
            )
        except Exception as exc:
            return {"available": False, "error": str(exc)}

    def _local_agent_available(self, payload: Dict[str, Any]) -> bool:
        status = self._local_agent_status(payload)
        return bool(status.get("reachable"))

    def _local_agent_request(
        self,
        path: str,
        *,
        method: str,
        payload: Optional[Dict[str, Any]],
        timeout: int,
        context: Optional[Dict[str, Any]] = None,
    ) -> tuple[bool, Dict[str, Any]]:
        context = context or payload or {}
        base = self._local_agent_base(context)
        url = f"{base}{path}"
        headers: Dict[str, str] = {"Accept": "application/json"}
        token = self._local_agent_token(context)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if payload is not None:
            headers["Content-Type"] = "application/json"
        try:
            response = requests.request(
                method, url, json=payload, headers=headers, timeout=timeout
            )
            response.raise_for_status()
            if not response.content:
                return True, {}
            return True, response.json()
        except Exception as exc:
            logger.debug(f"LM Studio local agent request failed: {exc}")
            return False, {"error": str(exc)}

    @staticmethod
    def _sanitize_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        reserved = {
            "via",
            "local_agent_host",
            "local_agent_port",
            "local_agent_token",
        }
        return {key: value for key, value in payload.items() if key not in reserved}

    @staticmethod
    def _local_agent_base(payload: Dict[str, Any]) -> str:
        host = payload.get("local_agent_host") or os.getenv(
            "AAS_LOCAL_AGENT_HOST", "127.0.0.1"
        )
        port = payload.get("local_agent_port") or os.getenv(
            "AAS_LOCAL_AGENT_PORT", "8031"
        )
        return f"http://{host}:{port}"

    @staticmethod
    def _local_agent_token(payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("local_agent_token") or os.getenv("AAS_LOCAL_AGENT_TOKEN")


def register(hub: Optional[Any] = None) -> LMStudioControlPlugin:
    logger.debug("LM Studio control plugin loaded")
    return LMStudioControlPlugin(hub)
