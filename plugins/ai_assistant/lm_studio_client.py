"""
LM Studio client with lightweight model routing.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import requests
from loguru import logger

from core.config import AASConfig, load_config


class LMStudioClient:
    def __init__(self, config: Optional[AASConfig] = None):
        self.config = config or load_config(use_db=False)
        self.base_url = getattr(
            self.config, "lm_studio_url", "http://localhost:1234"
        ).rstrip("/")
        self.default_model = os.getenv("LM_STUDIO_DEFAULT_MODEL")
        self.model_priority = _parse_priority_env(
            os.getenv("LM_STUDIO_MODEL_PRIORITY", "")
        )

    def is_available(self) -> bool:
        try:
            response = requests.get(f"{self.base_url}/v1/models", timeout=2)
            return response.status_code == 200
        except Exception:
            return False

    def list_models(self) -> List[Dict[str, Any]]:
        try:
            response = requests.get(f"{self.base_url}/v1/models", timeout=5)
            response.raise_for_status()
            data = response.json()
            return data.get("data", [])
        except Exception as exc:
            logger.warning(f"Failed to list LM Studio models: {exc}")
            return []

    def select_model(self, messages: List[Dict[str, Any]]) -> Optional[str]:
        models = [m.get("id") for m in self.list_models() if m.get("id")]
        if not models:
            return None

        if self.default_model:
            matched = _match_preference(self.default_model, models)
            if matched:
                return matched

        if self.model_priority:
            for entry in self.model_priority:
                matched = _match_preference(entry, models)
                if matched:
                    return matched

        task = _infer_task(messages)
        if task == "code":
            matched = _match_any(
                models, ["code", "coder", "program", "starcoder", "qwen2.5-coder"]
            )
            if matched:
                return matched
        if task == "vision":
            matched = _match_any(models, ["vision", "vl", "llava"])
            if matched:
                return matched

        matched = _match_any(models, ["instruct", "chat", "assistant"])
        if matched:
            return matched

        return models[0]

    def chat(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 256,
    ) -> Dict[str, Any]:
        selected_model = model or self.select_model(messages)
        if not selected_model:
            return {"content": "", "model": None}

        payload = {
            "model": selected_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        try:
            response = requests.post(
                f"{self.base_url}/v1/chat/completions", json=payload, timeout=60
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            return {"content": content, "model": selected_model}
        except Exception as exc:
            logger.warning(f"LM Studio chat failed: {exc}")
            return {"content": "", "model": selected_model}

    def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        max_tokens: int = 256,
    ) -> Dict[str, Any]:
        messages = [{"role": "user", "content": prompt}]
        return self.chat(messages, model=model, max_tokens=max_tokens)


def _parse_priority_env(raw: str) -> List[str]:
    if not raw:
        return []
    raw = raw.strip()
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
            return [str(item).strip() for item in parsed if str(item).strip()]
        except Exception:
            return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _match_preference(entry: str, models: List[str]) -> Optional[str]:
    entry = entry.strip().lower()
    if not entry:
        return None
    for model in models:
        if model.lower() == entry:
            return model
    for model in models:
        if entry in model.lower():
            return model
    return None


def _match_any(models: List[str], keywords: List[str]) -> Optional[str]:
    lowered = [model.lower() for model in models]
    for keyword in keywords:
        for idx, model in enumerate(lowered):
            if keyword in model:
                return models[idx]
    return None


def _infer_task(messages: List[Dict[str, Any]]) -> str:
    text = " ".join(_flatten_messages(messages)).lower()
    if any(
        k in text
        for k in [
            "code",
            "stacktrace",
            "compile",
            "function",
            "class",
            "bug",
            "exception",
        ]
    ):
        return "code"
    if any(k in text for k in ["image", "vision", "screenshot", "diagram", "photo"]):
        return "vision"
    return "chat"


def _flatten_messages(messages: List[Dict[str, Any]]) -> List[str]:
    parts: List[str] = []
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    text = item.get("text")
                    if isinstance(text, str):
                        parts.append(text)
    return parts
