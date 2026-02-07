"""AI Assistant plugin entrypoint.

The canonical implementation of `AIAssistant` lives in `core/ai_assistant.py`.
This module remains as the plugin entrypoint (register function).
"""

from __future__ import annotations

from typing import Any

from core.ai_assistant import AIAssistant, _env_truthy


def register(hub: Any):
    """Factory function for plugin registration."""
    prefer_local = _env_truthy("AAS_PREFER_LOCAL_LLM")
    assistant = AIAssistant(
        config=getattr(hub, "config", None), prefer_local=prefer_local
    )
    assistant.hub = hub
    return assistant


__all__ = ["AIAssistant", "register"]
