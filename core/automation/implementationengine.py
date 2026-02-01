from __future__ import annotations

"""Implementation engine for applying generated code artifacts."""

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger

from core.automation.codegenerator import (
    CodeGenerator,
    CodeGenerationRequest,
    CodeGenerationResult,
)
from core.file_applier import ApplyResult, ApplyStrategy, FileApplier, FileChange
from core.db_models import Task
from core.automation.integration_engine import PipelineRun, StageResult


def _env_flag(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class ImplementationRequest:
    task_id: Optional[str]
    title: str
    description: str
    language: str = "python"
    target_paths: List[str] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    apply_changes: bool = False
    dry_run: bool = True


@dataclass
class ImplementationResult:
    task_id: Optional[str]
    success: bool
    summary: str
    files: List[Dict[str, Any]] = field(default_factory=list)
    apply_results: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    raw_response: Optional[str] = None


class ImplementationEngine:
    """Generate and optionally apply code changes for tasks."""

    def __init__(
        self,
        hub: Any,
        *,
        code_generator: Optional[CodeGenerator] = None,
        file_applier: Optional[FileApplier] = None,
    ) -> None:
        self.hub = hub
        self.code_generator = code_generator or CodeGenerator()
        self.file_applier = file_applier or FileApplier()
        self.max_tasks = int(os.getenv("AAS_IMPLEMENT_MAX_TASKS", "5"))
        self.default_apply = _env_flag("AAS_IMPLEMENT_APPLY", False)
        self.default_dry_run = _env_flag("AAS_IMPLEMENT_DRY_RUN", True)

    def implement_request(self, request: ImplementationRequest) -> ImplementationResult:
        logger.info(
            "ImplementationEngine generating code for %s",
            request.task_id or request.title,
        )
        code_request = CodeGenerationRequest(
            title=request.title,
            description=request.description,
            language=request.language,
            target_paths=request.target_paths,
            constraints=request.constraints,
            context=request.context,
        )
        generated: CodeGenerationResult = self.code_generator.generate(code_request)
        if not generated.success:
            return ImplementationResult(
                task_id=request.task_id,
                success=False,
                summary=generated.summary,
                warnings=list(generated.notes),
                errors=list(generated.errors),
                raw_response=generated.raw_response,
            )

        files = [
            {
                "path": file.path,
                "description": file.description,
                "bytes": len(file.content.encode("utf-8")),
            }
            for file in generated.files
        ]

        apply_results: List[ApplyResult] = []
        if request.apply_changes:
            changes = [
                FileChange(
                    path=file.path,
                    content=file.content,
                    strategy=ApplyStrategy.BACKUP_THEN_OVERWRITE,
                )
                for file in generated.files
            ]
            apply_results = self.file_applier.apply_changes(
                changes, dry_run=request.dry_run
            )
        else:
            logger.info("ImplementationEngine apply disabled; skipping file writes.")

        return ImplementationResult(
            task_id=request.task_id,
            success=True,
            summary=generated.summary,
            files=files,
            apply_results=[result.__dict__ for result in apply_results],
            warnings=list(generated.notes),
            raw_response=generated.raw_response,
        )

    def implement_tasks(
        self,
        tasks: List[Dict[str, Any]],
        *,
        apply_changes: Optional[bool] = None,
        dry_run: Optional[bool] = None,
    ) -> List[ImplementationResult]:
        results: List[ImplementationResult] = []
        apply_flag = self.default_apply if apply_changes is None else apply_changes
        dry_flag = self.default_dry_run if dry_run is None else dry_run

        for task in tasks:
            request = ImplementationRequest(
                task_id=task.get("id"),
                title=task.get("title") or task.get("description") or "Untitled task",
                description=task.get("description") or task.get("title") or "",
                language=task.get("language", "python"),
                target_paths=list(task.get("target_paths", [])),
                constraints=list(task.get("constraints", [])),
                context=dict(task.get("context", {})),
                apply_changes=apply_flag,
                dry_run=dry_flag,
            )
            results.append(self.implement_request(request))
        return results

    def run_pipeline_stage(self, run: PipelineRun) -> StageResult:
        apply_flag = bool(run.metadata.get("implement_apply", self.default_apply))
        dry_flag = bool(run.metadata.get("implement_dry_run", self.default_dry_run))
        if run.metadata.get("dry_run"):
            dry_flag = True
            apply_flag = False

        tasks = self._collect_tasks(run)
        if not tasks:
            return StageResult(
                stage="implement",
                status="skipped",
                warnings=["No tasks available for implementation."],
            )

        results = self.implement_tasks(
            tasks[: self.max_tasks],
            apply_changes=apply_flag,
            dry_run=dry_flag,
        )

        errors = [err for result in results for err in result.errors]
        warnings = [warn for result in results for warn in result.warnings]
        success_count = sum(1 for r in results if r.success)
        status = "success"
        if success_count == 0:
            lowered = {err.lower() for err in errors}
            missing_ok = {
                "missing api key",
                "requests dependency missing",
                "requests is unavailable; code generation skipped.",
            }
            if lowered and lowered.issubset(missing_ok):
                status = "skipped"
                warnings.extend(errors)
                errors = []
            else:
                status = "failed" if errors else "skipped"
        elif success_count < len(results):
            status = "partial"

        return StageResult(
            stage="implement",
            status=status,
            output={
                "tasks_processed": len(results),
                "results": [r.__dict__ for r in results],
            },
            errors=errors,
            warnings=warnings,
        )

    def _collect_tasks(self, run: PipelineRun) -> List[Dict[str, Any]]:
        task_ids = list(run.task_ids or [])
        quest_id = run.quest_id

        with self.hub.db.get_session() as session:
            query = session.query(Task)
            if task_ids:
                query = query.filter(Task.id.in_(task_ids))
            elif quest_id:
                query = query.filter(Task.quest_id == quest_id)
            else:
                return []
            query = query.order_by(Task.id)
            rows = query.all()

        tasks: List[Dict[str, Any]] = []
        for row in rows:
            tasks.append(
                {
                    "id": row.id,
                    "title": row.title,
                    "description": row.description or "",
                    "priority": getattr(row.priority, "value", str(row.priority)),
                    "status": getattr(row.status, "value", str(row.status)),
                    "dependencies": list(row.dependencies or []),
                    "tags": list(row.tags or []),
                    "artifacts_path": row.artifacts_path,
                }
            )
        return tasks
