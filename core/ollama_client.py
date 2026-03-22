"""Local LLM support via LM Studio or Ollama with OpenAI fallback."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import requests
from loguru import logger

from core.config import AASConfig, load_config
from core.lm_studio_client import LMStudioClient
from core.presets import research_bundle as bundle


class OllamaClient:
    def __init__(self, config: Optional[AASConfig] = None):
        self.config = config or load_config(use_db=False)
        self.base_url = getattr(
            self.config, "ollama_base_url", "http://localhost:11434"
        )

    def is_available(self) -> bool:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            return response.status_code == 200
        except Exception:
            return False

    def list_models(self) -> List[Dict[str, Any]]:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
            data = response.json()
            return data.get("models", [])
        except Exception as e:
            logger.warning(f"Failed to list Ollama models: {e}")
            return []

    def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        max_tokens: int = 256,
    ) -> Dict[str, Any]:
        payload = {
            "model": model or "llama2",
            "prompt": prompt,
            "options": {"num_predict": max_tokens},
            "stream": False,
        }
        try:
            response = requests.post(
                f"{self.base_url}/api/generate", json=payload, timeout=30
            )
            response.raise_for_status()
            data = response.json()
            return {"response": data.get("response", "")}
        except Exception as e:
            logger.warning(f"Ollama generation failed: {e}")
            return {"response": ""}


class LLMProvider:
    def __init__(self, config: Optional[AASConfig] = None):
        self.config = config or load_config(use_db=False)
        self.local_mode = os.getenv("AAS_LOCAL_LLM_MODE", "auto").strip().lower()
        self.lm_studio = LMStudioClient(self.config)
        self.ollama = OllamaClient(self.config)
        self.context = bundle.create_context(config=self.config)
        self.local_backend: Optional[str] = None
        self.use_local = False
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o")
        self.anthropic_model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        self._refresh_local_state()

    def generate(
        self,
        prompt: str,
        prefer_local: bool = False,
        max_tokens: int = 128,
    ) -> str:
        if prefer_local:
            backend = self._refresh_local_state()
            if backend == "lm_studio":
                response = self.lm_studio.generate(prompt=prompt, max_tokens=max_tokens)
                return response.get("content", "")
            if backend == "ollama":
                response = self.ollama.generate(prompt=prompt, max_tokens=max_tokens)
                return response.get("response", "")

        messages = [{"role": "user", "content": prompt}]
        result = _run_sync(bundle.llm_complete(self.context, messages))
        if not result.strip():
            backend = self._refresh_local_state()
            if backend == "lm_studio":
                response = self.lm_studio.generate(prompt=prompt, max_tokens=max_tokens)
                return response.get("content", "")
            if backend == "ollama":
                response = self.ollama.generate(prompt=prompt, max_tokens=max_tokens)
                return response.get("response", "")
            return "OpenAI response unavailable."
        return result

    def chat(
        self,
        messages: List[Dict[str, Any]],
        prefer_local: bool = False,
        max_tokens: int = 256,
    ) -> Dict[str, Any]:
        if prefer_local:
            backend = self._refresh_local_state()
            if backend == "lm_studio":
                response = self.lm_studio.chat(messages, max_tokens=max_tokens)
                return {
                    "content": response.get("content", ""),
                    "model": response.get("model") or "lm_studio",
                }
            if backend == "ollama":
                prompt = "\n".join([msg.get("content", "") for msg in messages])
                response = self.ollama.generate(prompt=prompt, max_tokens=max_tokens)
                return {"content": response.get("response", ""), "model": "ollama"}

        content = _run_sync(bundle.llm_complete(self.context, messages))
        if not content.strip():
            backend = self._refresh_local_state()
            if backend == "lm_studio":
                response = self.lm_studio.chat(messages, max_tokens=max_tokens)
                return {
                    "content": response.get("content", ""),
                    "model": response.get("model") or "lm_studio",
                }
            if backend == "ollama":
                prompt = "\n".join([msg.get("content", "") for msg in messages])
                response = self.ollama.generate(prompt=prompt, max_tokens=max_tokens)
                return {"content": response.get("response", ""), "model": "ollama"}
            return {
                "content": "OpenAI response unavailable.",
                "model": self.context.model,
                "response_id": self.context.last_response_id,
            }
        return {
            "content": content,
            "model": self.context.model,
            "response_id": self.context.last_response_id,
        }

    def _refresh_local_state(self) -> Optional[str]:
        self.local_backend = self._select_local_backend()
        self.use_local = self.local_backend is not None
        return self.local_backend

    def get_local_backend(self) -> Optional[str]:
        """Return the active local backend, if any."""
        return self._refresh_local_state()

    def _select_local_backend(self) -> Optional[str]:
        if self.local_mode in {"lm_studio", "lmstudio"}:
            return "lm_studio" if self.lm_studio.is_available() else None
        if self.local_mode == "ollama":
            return "ollama" if self.ollama.is_available() else None
        if self.lm_studio.is_available():
            return "lm_studio"
        if self.ollama.is_available():
            return "ollama"
        return None


def _run_sync(coro):
    import asyncio

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        return asyncio.run_coroutine_threadsafe(coro, loop).result()
    return asyncio.run(coro)
