"""Multi-modal research service for web, code, and vision insights."""

from __future__ import annotations

import json
from datetime import datetime, UTC
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger

from core.config import AASConfig, load_config
from core.knowledge_manager import KnowledgeManager
from core.multimodal_vision import analyze_image_from_path
from core.presets import research_bundle as bundle
from core.multimodal_research_agent import MultiModalResearchAgent


@dataclass
class ResearchRequest:
    query: str
    include_web_search: bool = True
    include_code_analysis: bool = False
    image_paths: Optional[List[str]] = None
    code_snippets: Optional[List[str]] = None
    max_sources: int = 3
    output_format: str = "markdown"
    use_local_vision: bool = False
    store_to_knowledge: bool = True
    priority: str = "medium"  # low, medium, high
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ResearchResponse:
    report: bundle.ResearchReport
    formatted: str
    image_analyses: List[Dict[str, Any]]
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "report": self.report.to_dict(),
            "formatted": self.formatted,
            "image_analyses": self.image_analyses,
            "metadata": self.metadata,
        }


class MultiModalResearchService:
    def __init__(
        self,
        config: Optional[AASConfig] = None,
        model: Optional[str] = None,
        vision_model: Optional[str] = None,
        client: Optional[Any] = None,
        offline_mode: Optional[bool] = None,
        db: Optional[Any] = None,
    ) -> None:
        self.config = config or load_config(use_db=False)
        self.agent = MultiModalResearchAgent(
            config=self.config,
            model=model,
            vision_model=vision_model,
            client=client,
            offline_mode=offline_mode,
        )
        self.knowledge = KnowledgeManager(config=self.config, db=db)

    async def run(self, request: ResearchRequest) -> ResearchResponse:
        if not request.query.strip():
            raise ValueError("query is required")

        # 1. Resource Gating: Skip low/medium priority research if system is overloaded
        if request.priority != "high":
            try:
                import psutil
                cpu = psutil.cpu_percent(interval=0.1)
                mem = psutil.virtual_memory().percent
                if cpu > 90 or mem > 90:
                    logger.warning(f"Skipping {request.priority} research due to system load: CPU {cpu}%, MEM {mem}%")
                    raise RuntimeError("System resource limit exceeded for research.")
            except ImportError:
                pass # psutil not available, skip check

        image_analyses: List[Dict[str, Any]] = []
        use_local = request.use_local_vision or self.agent.offline_mode

        if use_local and request.image_paths:
            for path in request.image_paths:
                try:
                    analysis = await analyze_image_from_path(path)
                    image_analyses.append(
                        {
                            "image_path": path,
                            "summary": _summarize_local_analysis(analysis),
                            "raw": analysis,
                        }
                    )
                except Exception as exc:
                    image_analyses.append(
                        {
                            "image_path": path,
                            "summary": f"Local analysis failed: {exc}",
                            "raw": {"error": str(exc)},
                        }
                    )

        if use_local:
            context = self.agent.context
            sources = []
            if request.include_web_search:
                sources = await bundle.web_search(
                    context, request.query, request.max_sources
                )

            code_results: List[Dict[str, Any]] = []
            if request.include_code_analysis:
                snippets = request.code_snippets or [
                    bundle._default_code_snippet(request.query)
                ]
                for snippet in snippets:
                    code_results.append(await bundle.execute_code(context, snippet))

            summary, findings, confidence = await bundle.summarize_research(
                context,
                query=request.query,
                sources=sources,
                image_analyses=[i["summary"] for i in image_analyses],
                code_results=code_results,
            )

            report = bundle.ResearchReport(
                query=request.query,
                summary=summary,
                findings=findings,
                sources=sources,
                images_analyzed=len(image_analyses),
                code_results=code_results,
                generated_at=datetime.now(UTC),
                confidence=confidence,
                metadata={
                    "source_count": len(sources),
                    "code_results": len(code_results),
                    "offline_mode": self.agent.offline_mode,
                },
            )
        else:
            report = await self.agent.research(
                request.query,
                include_web_search=request.include_web_search,
                include_code_analysis=request.include_code_analysis,
                image_paths=request.image_paths,
                code_snippets=request.code_snippets,
                max_sources=request.max_sources,
            )

        formatted = self.agent.format_report(report, request.output_format)

        if request.store_to_knowledge:
            # Run ingestion in background to avoid blocking response
            asyncio.create_task(
                asyncio.to_thread(self._store_report, report, formatted, request)
            )

        metadata = {
            "offline_mode": self.agent.offline_mode,
            "last_response_id": self.agent.last_response_id,
            **(request.metadata or {}),
        }

        return ResearchResponse(
            report=report,
            formatted=formatted,
            image_analyses=image_analyses,
            metadata=metadata,
        )

    def _store_report(
        self, report: bundle.ResearchReport, formatted: str, request: ResearchRequest
    ) -> None:
        try:
            doc_id = f"research:{report.query[:80]}".replace(" ", "_")
            metadata = {
                "query": report.query,
                "confidence": report.confidence,
                "images_analyzed": report.images_analyzed,
                "source_count": len(report.sources),
                "mode": request.output_format,
            }
            self.knowledge.ingest_document(
                formatted,
                doc_id=doc_id,
                doc_type="research_report",
                metadata=metadata,
            )
        except Exception as exc:
            logger.warning(f"Failed to store research report: {exc}")


def _summarize_local_analysis(analysis: Dict[str, Any]) -> str:
    try:
        text = analysis.get("text_extraction", {}).get("text")
        entities = analysis.get("text_extraction", {}).get("entities", [])
        confidence = analysis.get("confidence", 0.0)
        summary = analysis.get("cross_modal_insights", {}).get(
            "integrated_understanding", ""
        )
        parts = []
        if summary:
            parts.append(summary)
        if text:
            parts.append(f"OCR: {text[:160]}")
        if entities:
            parts.append(f"Entities: {', '.join(entities[:8])}")
        parts.append(f"Confidence: {confidence:.2f}")
        return " | ".join(parts)
    except Exception:
        return json.dumps(analysis)[:200]
