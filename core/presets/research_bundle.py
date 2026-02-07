"""
Research Preset Bundle

Shared, stateless helpers for multi-modal research workflows.
"""

from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, UTC
from typing import Any, Dict, List, Optional

from loguru import logger

try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None

from core.config import AASConfig, load_config


@dataclass
class ResearchSource:
    url: str
    title: str
    snippet: str
    relevance: float = 0.5

    def to_dict(self) -> Dict[str, Any]:
        return {
            "url": self.url,
            "title": self.title,
            "snippet": self.snippet,
            "relevance": self.relevance,
        }


@dataclass
class ResearchReport:
    query: str
    summary: str
    findings: List[str]
    sources: List[ResearchSource]
    images_analyzed: int
    code_results: List[Dict[str, Any]]
    generated_at: datetime
    confidence: float
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "summary": self.summary,
            "findings": self.findings,
            "sources": [source.to_dict() for source in self.sources],
            "images_analyzed": self.images_analyzed,
            "code_results": self.code_results,
            "generated_at": self.generated_at.isoformat(),
            "confidence": self.confidence,
            "metadata": self.metadata,
        }


@dataclass
class ResearchBundleContext:
    config: AASConfig
    model: str
    vision_model: str
    client: Optional[Any]
    offline_mode: bool
    responses_api_enabled: bool
    enable_web_search: bool
    enable_code_interpreter: bool
    enable_file_search: bool
    max_output_chars: int = 4000
    last_response_id: Optional[str] = None


def create_context(
    config: Optional[AASConfig] = None,
    model: Optional[str] = None,
    vision_model: Optional[str] = None,
    client: Optional[Any] = None,
    offline_mode: Optional[bool] = None,
    max_output_chars: int = 4000,
) -> ResearchBundleContext:
    resolved_config = config or load_config(use_db=False)
    resolved_model = model or getattr(resolved_config, "openai_model", "gpt-4o")
    resolved_vision_model = vision_model or "gpt-4o"

    api_key = None
    if hasattr(resolved_config, "openai_api_key"):
        api_key = resolved_config.openai_api_key.get_secret_value()

    resolved_offline_mode = (
        offline_mode
        if offline_mode is not None
        else (not api_key or api_key.lower() == "placeholder" or OpenAI is None)
    )

    resolved_client = client
    if not resolved_client and not resolved_offline_mode and OpenAI is not None:
        resolved_client = OpenAI(api_key=api_key)
    if not resolved_client and resolved_offline_mode:
        resolved_client = object()

    return ResearchBundleContext(
        config=resolved_config,
        model=resolved_model,
        vision_model=resolved_vision_model,
        client=resolved_client,
        offline_mode=resolved_offline_mode,
        responses_api_enabled=getattr(resolved_config, "responses_api_enabled", True),
        enable_web_search=getattr(resolved_config, "enable_web_search", True),
        enable_code_interpreter=getattr(
            resolved_config, "enable_code_interpreter", True
        ),
        enable_file_search=getattr(resolved_config, "enable_file_search", True),
        max_output_chars=max_output_chars,
    )


async def web_search(
    context: ResearchBundleContext,
    query: str,
    num_results: int = 3,
) -> List[ResearchSource]:
    if not context.enable_web_search:
        logger.info("Web search disabled in config")
        return []

    if (
        context.offline_mode
        or context.client is None
        or not hasattr(context.client, "responses")
    ):
        return _mock_sources(query, num_results)

    prompt = (
        "Search the web for the query below. Return a JSON list of results, each with "
        "title, url, snippet, relevance (0-1).\n\nQuery: "
        f"{query}"
    )
    messages = [{"role": "user", "content": prompt}]
    tools = [{"type": "web_search"}]

    try:
        text = await llm_complete(context, messages, tools=tools, model=context.model)
        sources = _parse_sources(text)
        return sources or _mock_sources(query, num_results)
    except Exception as e:
        logger.warning(f"Web search failed, falling back to mock results: {e}")
        return _mock_sources(query, num_results)


async def execute_code(
    context: ResearchBundleContext,
    code: str,
    language: str = "python",
    timeout: int = 10,
) -> Dict[str, Any]:
    if not code.strip():
        return {"success": False, "output": "", "error": "Empty code input"}

    if (
        context.enable_code_interpreter
        and context.responses_api_enabled
        and not context.offline_mode
        and context.client is not None
        and hasattr(context.client, "responses")
    ):
        try:
            return await _execute_code_openai(context, code, language)
        except Exception as e:
            logger.warning(
                f"OpenAI code interpreter failed, falling back to local: {e}"
            )

    return await _execute_code_local(context, code, language, timeout)


async def analyze_image(
    context: ResearchBundleContext,
    image_path: str,
    prompt: str,
) -> str:
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")

    if context.offline_mode or not context.client:
        return "Offline mode: image analysis unavailable."

    data_url = _image_to_data_url(image_path)
    content = [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
    ]
    messages = [{"role": "user", "content": content}]

    try:
        response_text = await llm_complete(
            context,
            messages,
            model=context.vision_model,
            temperature=0.2,
        )
        return response_text.strip() or "No analysis returned."
    except Exception as e:
        logger.warning(f"Vision analysis failed: {e}")
        return "Vision analysis failed."


async def summarize_research(
    context: ResearchBundleContext,
    query: str,
    sources: List[ResearchSource],
    image_analyses: List[str],
    code_results: List[Dict[str, Any]],
) -> tuple[str, List[str], float]:
    if context.offline_mode or not context.client:
        summary = (
            f"Research summary for '{query}' based on {len(sources)} sources "
            f"and {len(image_analyses)} images."
        )
        findings = [
            f"Collected {len(sources)} sources for review.",
            f"Executed {len(code_results)} code tasks.",
        ]
        return summary, findings, 0.5

    sources_text = (
        "\n".join([f"- {s.title} ({s.url}): {s.snippet}" for s in sources]) or "None"
    )
    images_text = "\n".join([f"- {analysis}" for analysis in image_analyses]) or "None"
    code_text = (
        "\n".join(
            [
                f"- success={result.get('success')} output={result.get('output', '')[:200]}"
                for result in code_results
            ]
        )
        or "None"
    )

    prompt = (
        "You are a research analyst. Summarize the research inputs below. "
        "Return JSON with keys: summary (string), findings (list of strings), "
        "confidence (0-1).\n\n"
        f"Query: {query}\n\nSources:\n{sources_text}\n\n"
        f"Image Analyses:\n{images_text}\n\nCode Results:\n{code_text}"
    )
    messages = [{"role": "user", "content": prompt}]

    text = await llm_complete(context, messages, model=context.model, temperature=0.2)
    if not text:
        summary = f"Summary for {query}."
        findings = []
        if sources:
            findings.append(f"Reviewed {len(sources)} sources.")
        if image_analyses:
            findings.append(f"Analyzed {len(image_analyses)} images.")
        if code_results:
            findings.append(f"Executed {len(code_results)} code tasks.")
        if not findings:
            findings = ["No findings available."]
        return summary, findings, 0.4
    parsed = _safe_json(text)
    if parsed:
        summary = str(parsed.get("summary", "")).strip()
        findings = parsed.get("findings", [])
        if isinstance(findings, str):
            findings = [findings]
        confidence = float(parsed.get("confidence", 0.6))
        return summary or text, [str(f) for f in findings], confidence

    summary = text.strip() if text else f"Summary for {query}."
    findings = _extract_findings(text)
    return summary, findings, 0.6


async def build_report(
    context: ResearchBundleContext,
    query: str,
    include_web_search: bool = True,
    include_code_analysis: bool = False,
    image_paths: Optional[List[str]] = None,
    code_snippets: Optional[List[str]] = None,
    max_sources: int = 3,
) -> ResearchReport:
    sources_task = None
    if include_web_search:
        sources_task = asyncio.create_task(
            web_search(context, query, num_results=max_sources)
        )

    image_tasks = []
    if image_paths:
        for path in image_paths:
            image_tasks.append(asyncio.create_task(analyze_image(context, path, query)))

    code_results: List[Dict[str, Any]] = []
    if include_code_analysis:
        if not code_snippets:
            code_snippets = [_default_code_snippet(query)]
        for snippet in code_snippets:
            code_results.append(await execute_code(context, snippet))

    sources = await sources_task if sources_task else []
    image_analyses = await asyncio.gather(*image_tasks) if image_tasks else []

    summary, findings, confidence = await summarize_research(
        context,
        query=query,
        sources=sources,
        image_analyses=image_analyses,
        code_results=code_results,
    )

    return ResearchReport(
        query=query,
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
            "offline_mode": context.offline_mode,
        },
    )


def format_report(report: ResearchReport, output_format: str = "markdown") -> str:
    if output_format == "json":
        return json.dumps(report.to_dict(), indent=2)

    lines = [
        "# Research Report",
        "",
        "## Query",
        report.query,
        "",
        "## Summary",
        report.summary,
    ]

    if report.findings:
        lines.extend(["", "## Findings"])
        for finding in report.findings:
            lines.append(f"- {finding}")

    if report.sources:
        lines.extend(["", "## Sources"])
        for idx, source in enumerate(report.sources, 1):
            lines.append(f"{idx}. {source.title} ({source.url})")
            if source.snippet:
                lines.append(f"   - {source.snippet}")

    if report.code_results:
        lines.extend(["", "## Code Results"])
        for idx, result in enumerate(report.code_results, 1):
            status = "success" if result.get("success") else "failed"
            lines.append(f"{idx}. Status: {status}")
            output = result.get("output", "")
            if output:
                lines.append("   Output:")
                lines.append("   " + output.replace("\n", "\n   "))
            error = result.get("error", "")
            if error:
                lines.append("   Error:")
                lines.append("   " + error.replace("\n", "\n   "))

    lines.append("")
    lines.append(f"Confidence: {report.confidence:.0%}")
    return "\n".join(lines)


def _safe_json(text: str) -> Optional[Any]:
    if not text:
        return None
    cleaned = text.strip()
    if "```" in cleaned:
        cleaned = cleaned.split("```", 1)[-1].strip()
    try:
        return json.loads(cleaned)
    except Exception:
        return None


def _parse_sources(text: str) -> List[ResearchSource]:
    parsed = _safe_json(text)
    if isinstance(parsed, list):
        return _normalize_sources(parsed)
    if isinstance(parsed, dict) and "sources" in parsed:
        return _normalize_sources(parsed.get("sources", []))
    return []


def _normalize_sources(sources: List[Any]) -> List[ResearchSource]:
    normalized = []
    for idx, item in enumerate(sources, 1):
        if isinstance(item, ResearchSource):
            normalized.append(item)
            continue
        if isinstance(item, dict):
            normalized.append(
                ResearchSource(
                    url=str(item.get("url", f"https://example.com/{idx}")),
                    title=str(item.get("title", f"Source {idx}")),
                    snippet=str(item.get("snippet", "")),
                    relevance=float(item.get("relevance", 0.5)),
                )
            )
            continue
        normalized.append(
            ResearchSource(
                url=f"https://example.com/{idx}",
                title=str(item),
                snippet="",
                relevance=0.5,
            )
        )
    return normalized


def _mock_sources(query: str, num_results: int) -> List[ResearchSource]:
    sources = []
    for idx in range(num_results):
        sources.append(
            ResearchSource(
                url=f"https://example.com/{idx + 1}",
                title=f"Mock result {idx + 1} for {query}",
                snippet="Mock snippet for offline mode.",
                relevance=0.5,
            )
        )
    return sources


def _extract_findings(text: str) -> List[str]:
    if not text:
        return []
    lines = [line.strip("- ") for line in text.splitlines() if line.strip()]
    return lines[:5] if lines else [text.strip()]


def _default_code_snippet(query: str) -> str:
    escaped = query.replace('"', "'")
    return (
        "print('Research analysis placeholder')\n"
        f"print('Query: {escaped}')\n"
        "print('No code snippet provided; add code_snippets for analysis.')\n"
    )


def _image_to_data_url(image_path: str) -> str:
    mime_type, _ = mimetypes.guess_type(image_path)
    if not mime_type:
        mime_type = "application/octet-stream"
    with open(image_path, "rb") as file_handle:
        encoded = base64.b64encode(file_handle.read()).decode("utf-8")
    return f"data:{mime_type};base64,{encoded}"


def _response_text(response: Any) -> str:
    if response is None:
        return ""
    text = getattr(response, "output_text", None)
    if text:
        return str(text).strip()
    output = getattr(response, "output", None)
    if output:
        for item in output:
            content = getattr(item, "content", None)
            if not content:
                continue
            for block in content:
                if hasattr(block, "text"):
                    return str(block.text).strip()
    choices = getattr(response, "choices", None)
    if choices:
        first = choices[0]
        message = getattr(first, "message", None)
        if message and hasattr(message, "content"):
            return str(message.content).strip()
    return str(response).strip()


def _response_inputs(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{"role": msg["role"], "content": msg["content"]} for msg in messages]


async def llm_complete(
    context: ResearchBundleContext,
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
    model: Optional[str] = None,
    temperature: float = 0.0,
) -> str:
    if context.offline_mode or context.client is None:
        return ""

    if not hasattr(context.client, "responses") and not hasattr(context.client, "chat"):
        return ""

    model_name = model or context.model
    response = None

    if context.responses_api_enabled and hasattr(context.client, "responses"):
        try:
            response = await asyncio.to_thread(
                context.client.responses.create,
                model=model_name,
                input=_response_inputs(messages),
                tools=tools,
                temperature=temperature,
            )
            context.last_response_id = getattr(response, "id", None)
            return _response_text(response)
        except Exception as e:
            logger.warning(f"Responses API failed, falling back to chat: {e}")

    if hasattr(context.client, "chat") and hasattr(context.client.chat, "completions"):
        try:
            response = await asyncio.to_thread(
                context.client.chat.completions.create,
                model=model_name,
                messages=messages,
                temperature=temperature,
            )
            return _response_text(response)
        except Exception as e:
            logger.warning(f"Chat completion failed: {e}")
            return ""

    return ""


async def _execute_code_openai(
    context: ResearchBundleContext,
    code: str,
    language: str,
) -> Dict[str, Any]:
    prompt = (
        "Execute the following code and return the output. "
        "Include any errors if execution fails.\n\n"
        f"Language: {language}\n{code}"
    )
    messages = [{"role": "user", "content": prompt}]
    tools = [{"type": "code_interpreter"}]

    text = await llm_complete(context, messages, tools=tools, model=context.model)
    return {
        "success": True,
        "output": text.strip()[: context.max_output_chars],
        "error": "",
    }


async def _execute_code_local(
    context: ResearchBundleContext,
    code: str,
    language: str,
    timeout: int,
) -> Dict[str, Any]:
    if language.lower() != "python":
        return {
            "success": False,
            "output": "",
            "error": f"Unsupported language: {language}",
        }

    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        code,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        process.kill()
        return {
            "success": False,
            "output": "",
            "error": f"Execution timed out after {timeout}s",
        }

    output = stdout.decode("utf-8", errors="ignore").strip()
    error = stderr.decode("utf-8", errors="ignore").strip()
    output = output[: context.max_output_chars]
    error = error[: context.max_output_chars]

    return {
        "success": process.returncode == 0,
        "output": output,
        "error": error,
        "return_code": process.returncode,
    }
