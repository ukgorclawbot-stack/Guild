"""Shared accessors for exposing UAF workflow and pattern capabilities."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from uaf.orchestrator import UnifiedAgentOrchestrator
from uaf.pattern_detector import PatternDetector
from uaf.workflows import WorkflowConfig, WorkflowEngine, WorkflowTask


def _build_workflow_task(spec: dict[str, Any]) -> WorkflowTask:
    return WorkflowTask(
        id=str(spec.get("id") or "").strip(),
        description=str(spec.get("description") or "").strip(),
        task_type=str(spec.get("task_type") or "").strip(),
        depends_on=[
            str(dep).strip()
            for dep in (spec.get("depends_on") or [])
            if str(dep).strip()
        ],
        metadata=dict(spec.get("metadata") or {}),
    )


def _serialize_workflow_task(task: WorkflowTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "description": task.description,
        "task_type": task.task_type,
        "depends_on": list(task.depends_on),
        "status": task.status.value,
        "result": task.result,
        "error": task.error,
        "elapsed_ms": task.elapsed_ms,
    }


def _resolve_orchestrator(orchestrator: Any | None = None) -> Any:
    if orchestrator is not None:
        return orchestrator
    return UnifiedAgentOrchestrator(
        enable_caching=False,
        enable_lmstudio=False,
        enable_opencode=False,
    )


def execute_workflow_dag(
    task_specs: list[dict[str, Any]],
    *,
    config: dict[str, Any] | None = None,
    orchestrator: Any | None = None,
) -> dict[str, Any]:
    tasks = [_build_workflow_task(spec) for spec in task_specs]
    if any(not task.id or not task.description or not task.task_type for task in tasks):
        return {"ok": False, "error": "each task requires id, description, and task_type"}

    workflow_config = WorkflowConfig(**(config or {}))
    resolved_orchestrator = _resolve_orchestrator(orchestrator)
    engine = WorkflowEngine(resolved_orchestrator, workflow_config)
    try:
        result = engine.execute_dag(tasks)
    finally:
        engine.close()

    return {
        "ok": True,
        "status": result.status.value,
        "results": result.results,
        "errors": result.errors,
        "metadata": result.metadata,
        "total_elapsed_ms": result.total_elapsed_ms,
        "tasks": [_serialize_workflow_task(task) for task in result.tasks],
    }


def extract_incident_patterns(events: list[dict[str, Any]]) -> dict[str, Any]:
    detector = PatternDetector()
    patterns = detector.extract_patterns(events)
    return {
        "ok": True,
        "count": len(patterns),
        "patterns": [pattern.to_dict() for pattern in patterns],
    }


def repository_plugin_root() -> Path:
    return Path(__file__).resolve().parents[1] / "plugins" / "uaf_core_tools"
