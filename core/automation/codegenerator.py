from __future__ import annotations

"""Lightweight code generation helper for automation workflows."""

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None

from core.config import AASConfig, load_config


@dataclass
class CodeFile:
    path: str
    content: str
    description: Optional[str] = None


@dataclass
class CodeGenerationRequest:
    title: str
    description: str
    language: str = "python"
    max_tokens: int = 1200
    temperature: float = 0.2
    target_paths: List[str] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CodeGenerationResult:
    success: bool
    summary: str
    files: List[CodeFile] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    raw_response: Optional[str] = None
    errors: List[str] = field(default_factory=list)


class CodeGenerator:
    """Generate code artifacts from structured requests using an LLM."""

    def __init__(
        self,
        config: Optional[AASConfig] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        self.config = config or load_config(use_db=False)
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.base_url = (
            base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        ).rstrip("/")
        self.api_key = os.getenv("OPENAI_API_KEY") or os.getenv(
            "OPENAI_PROJECT_API_KEY"
        )

    def generate(self, request: CodeGenerationRequest) -> CodeGenerationResult:
        if requests is None:
            return CodeGenerationResult(
                success=False,
                summary="requests is unavailable; code generation skipped.",
                errors=["requests dependency missing"],
            )

        if not self.api_key:
            return CodeGenerationResult(
                success=False,
                summary="OPENAI_API_KEY not configured; generation skipped.",
                errors=["missing api key"],
            )

        messages = self._build_messages(request)
        content = self._call_chat_completion(messages, request)
        if not content:
            return CodeGenerationResult(
                success=False,
                summary="No response from model.",
                raw_response=content,
                errors=["empty response"],
            )

        parsed = _parse_json(content)
        if not isinstance(parsed, dict):
            return CodeGenerationResult(
                success=False,
                summary="Model response was not valid JSON.",
                raw_response=content,
                errors=["invalid json"],
            )

        summary = str(parsed.get("summary") or "Generated code artifacts.")
        notes = [str(n) for n in parsed.get("notes", []) if n]
        files: List[CodeFile] = []
        for entry in parsed.get("files", []):
            if not isinstance(entry, dict):
                continue
            path = entry.get("path")
            content_text = entry.get("content")
            if not path or content_text is None:
                continue
            files.append(
                CodeFile(
                    path=str(path),
                    content=str(content_text),
                    description=entry.get("description"),
                )
            )

        return CodeGenerationResult(
            success=True,
            summary=summary,
            files=files,
            notes=notes,
            raw_response=content,
        )

    def _build_messages(self, request: CodeGenerationRequest) -> List[Dict[str, str]]:
        system_prompt = (
            "You are a senior software engineer. Generate code changes based on the request. "
            "Respond ONLY with JSON in the following shape:\n"
            "{\n"
            '  "summary": "short summary",\n'
            '  "files": [{"path": "path/to/file", "content": "...", "description": "optional"}],\n'
            '  "notes": ["optional note"]\n'
            "}\n"
            "Do not include backticks or markdown."
        )

        constraints = (
            "\n".join(f"- {c}" for c in request.constraints)
            if request.constraints
            else "None"
        )
        targets = "\n".join(request.target_paths) if request.target_paths else "None"
        context = json.dumps(request.context, indent=2) if request.context else "{}"

        user_prompt = (
            f"Title: {request.title}\n"
            f"Description: {request.description}\n"
            f"Language: {request.language}\n"
            f"Target paths:\n{targets}\n"
            f"Constraints:\n{constraints}\n"
            f"Context:\n{context}\n"
        )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def _call_chat_completion(
        self, messages: List[Dict[str, str]], request: CodeGenerationRequest
    ) -> Optional[str]:
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        url = f"{self.base_url}/chat/completions"
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
        except Exception as exc:
            logger.warning(f"Code generation request failed: {exc}")
            return None

        if response.status_code >= 300:
            logger.warning(
                f"Code generation failed: {response.status_code} {response.text}"
            )
            return None

        try:
            data = response.json()
        except Exception as exc:
            logger.warning(f"Failed to parse code generation response: {exc}")
            return None

        choices = data.get("choices") or []
        if not choices:
            return None
        message = choices[0].get("message") or {}
        return message.get("content")


def _parse_json(content: str) -> Optional[Any]:
    if not content:
        return None
    cleaned = content.strip()
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0]
    elif "```" in cleaned:
        cleaned = cleaned.split("```", 1)[1].split("```", 1)[0]
    try:
        return json.loads(cleaned)
    except Exception:
        return None
