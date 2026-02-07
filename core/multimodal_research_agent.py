"""Multi-Modal Research Agent.

This is a shared library module (kernel-safe) that wraps the core research preset
bundle. Plugins may import this module, but `core/` must not import from `plugins/`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.config import AASConfig
from core.presets import research_bundle as bundle

ResearchSource = bundle.ResearchSource
ResearchReport = bundle.ResearchReport


class MultiModalResearchAgent:
    """Multi-modal research agent with web, vision, and code analysis."""

    def __init__(
        self,
        config: Optional[AASConfig] = None,
        model: Optional[str] = None,
        vision_model: Optional[str] = None,
        client: Optional[Any] = None,
        offline_mode: Optional[bool] = None,
        max_output_chars: int = 4000,
    ):
        default_model = model or "gpt-4o"
        self.context = bundle.create_context(
            config=config,
            model=default_model,
            vision_model=vision_model,
            client=client,
            offline_mode=offline_mode,
            max_output_chars=max_output_chars,
        )
        self.model = self.context.model
        self.client = self.context.client
        self.offline_mode = self.context.offline_mode

    @property
    def last_response_id(self) -> Optional[str]:
        return self.context.last_response_id

    async def web_search(
        self, query: str, num_results: int = 3
    ) -> List[ResearchSource]:
        return await bundle.web_search(self.context, query, num_results)

    async def execute_code(
        self,
        code: str,
        language: str = "python",
        timeout: int = 10,
    ) -> Dict[str, Any]:
        return await bundle.execute_code(self.context, code, language, timeout)

    async def analyze_image(self, image_path: str, prompt: str) -> str:
        return await bundle.analyze_image(self.context, image_path, prompt)

    async def research(
        self,
        query: str,
        include_web_search: bool = True,
        include_code_analysis: bool = False,
        image_paths: Optional[List[str]] = None,
        code_snippets: Optional[List[str]] = None,
        max_sources: int = 3,
    ) -> ResearchReport:
        return await bundle.build_report(
            self.context,
            query=query,
            include_web_search=include_web_search,
            include_code_analysis=include_code_analysis,
            image_paths=image_paths,
            code_snippets=code_snippets,
            max_sources=max_sources,
        )

    def format_report(
        self, report: ResearchReport, output_format: str = "markdown"
    ) -> str:
        return bundle.format_report(report, output_format)
