"""AI assistant library.

This is a shared implementation that plugins can wrap, but `core/` must not
import from `plugins/`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from core.config import AASConfig, load_config
from core.multimodal_research_agent import MultiModalResearchAgent
from core.ollama_client import LLMProvider
from core.presets import research_bundle as bundle


@dataclass
class AssistantResponse:
    content: str
    model: str
    response_id: Optional[str] = None


class AIAssistant:
    """High-level AI assistant that wraps the research preset bundle."""

    def __init__(
        self,
        config: Optional[AASConfig] = None,
        prefer_local: bool = False,
        model: Optional[str] = None,
        vision_model: Optional[str] = None,
    ):
        self.hub: Optional[Any] = None
        self.config = config or load_config(use_db=False)
        self.prefer_local = prefer_local
        self.context = bundle.create_context(
            config=self.config,
            model=model,
            vision_model=vision_model,
        )
        self.last_response_id: Optional[str] = None
        self.local_provider: Optional[LLMProvider] = None
        self._research_agent: Optional[MultiModalResearchAgent] = None
        if self.prefer_local:
            try:
                self.local_provider = LLMProvider(self.config)
            except Exception:
                self.local_provider = None

    async def ask(
        self,
        prompt: str,
        context: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if context:
            messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": prompt})

        if self.prefer_local and self.local_provider:
            backend = self.local_provider.get_local_backend()
            if backend:
                return self.local_provider.generate(
                    "\n".join([msg["content"] for msg in messages]),
                    prefer_local=True,
                )
        response = await bundle.llm_complete(
            self.context, messages, model=self.context.model
        )
        self.last_response_id = self.context.last_response_id
        return response

    async def research(
        self,
        query: str,
        include_web_search: bool = True,
        include_code_analysis: bool = False,
        image_paths: Optional[List[str]] = None,
        code_snippets: Optional[List[str]] = None,
        max_sources: int = 3,
        output_format: str = "markdown",
    ) -> Dict[str, Any]:
        agent = self._ensure_research_agent()
        report = await agent.research(
            query,
            include_web_search=include_web_search,
            include_code_analysis=include_code_analysis,
            image_paths=image_paths,
            code_snippets=code_snippets,
            max_sources=max_sources,
        )
        formatted = agent.format_report(report, output_format)
        self.last_response_id = agent.last_response_id
        return {
            "report": report.to_dict(),
            "formatted": formatted,
            "response_id": agent.last_response_id,
        }

    def chat(self, messages: List[Dict[str, Any]], model: Optional[str] = None) -> str:
        if self.prefer_local and self.local_provider:
            return self.local_provider.chat(messages, prefer_local=True).get(
                "content", ""
            )
        response = bundle.llm_complete(
            self.context, messages, model=model or self.context.model
        )
        resolved = _run_sync(response)
        self.last_response_id = self.context.last_response_id
        return resolved

    def generate_strategy(self, game_state: str) -> str:
        prompt = (
            "Given the game state, provide a concise strategy plan with 3-5 steps. "
            f"Game state: {game_state}"
        )
        return self.chat([{"role": "user", "content": prompt}])

    def _ensure_research_agent(self) -> MultiModalResearchAgent:
        if self._research_agent is None:
            self._research_agent = MultiModalResearchAgent(
                config=self.config,
                model=self.context.model,
                vision_model=self.context.vision_model,
                client=self.context.client,
                offline_mode=self.context.offline_mode,
            )
        return self._research_agent


def _run_sync(coro):
    import asyncio

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        return asyncio.run_coroutine_threadsafe(coro, loop).result()
    return asyncio.run(coro)


def _env_truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}
