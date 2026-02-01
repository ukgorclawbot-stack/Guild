from __future__ import annotations

"""Implementation engine for applying generated code artifacts."""

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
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


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip().lower())
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    return cleaned or "task"


class GitSafety:
    """Optional git safety helpers for implementation runs."""

    def __init__(
        self,
        repo_root: Path,
        *,
        enabled: bool,
        create_branch: bool,
        commit: bool,
        branch_prefix: str,
        branch_name: Optional[str] = None,
        commit_message: Optional[str] = None,
    ) -> None:
        self.repo_root = repo_root
        self.enabled = enabled
        self.create_branch = create_branch
        self.commit = commit
        self.branch_prefix = branch_prefix
        self.branch_name = branch_name
        self.commit_message = commit_message

    def _run(self, args: List[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git"] + args,
            cwd=str(self.repo_root),
            capture_output=True,
            text=True,
        )

    def _available(self) -> bool:
        if not self.enabled:
            return False
        result = self._run(["rev-parse", "--is-inside-work-tree"])
        return result.returncode == 0

    def ensure_branch(self, task_id: Optional[str], title: str) -> Optional[str]:
        if not self.enabled or not self.create_branch:
            return None
        if not self._available():
            logger.warning("Git safety enabled but repository not detected.")
            return None

        if self.branch_name:
            branch = self.branch_name
        else:
            token = _slugify(task_id or title)
            branch = f"{self.branch_prefix}/{token}"

        exists = self._run(["rev-parse", "--verify", f"refs/heads/{branch}"])
        if exists.returncode == 0:
            logger.info(f"Git branch {branch} already exists; leaving branch as-is.")
            return branch

        created = self._run(["checkout", "-b", branch])
        if created.returncode != 0:
            logger.warning(
                f"Failed to create branch {branch}: {created.stderr.strip()}"
            )
            return None
        logger.info(f"Created git branch {branch}")
        return branch

    def stage_files(self, paths: List[str]) -> bool:
        if not self.enabled:
            return False
        if not self._available():
            logger.warning("Git safety enabled but repository not detected.")
            return False
        if not paths:
            return False
        result = self._run(["add", "--"] + sorted(set(paths)))
        if result.returncode != 0:
            logger.warning(f"Git add failed: {result.stderr.strip()}")
            return False
        return True

    def commit_changes(self, message: str) -> bool:
        if not self.enabled or not self.commit:
            return False
        if not self._available():
            logger.warning("Git safety enabled but repository not detected.")
            return False
        pending = self._run(["diff", "--cached", "--name-only"])
        if pending.returncode != 0:
            logger.warning(f"Git diff failed: {pending.stderr.strip()}")
            return False
        if not pending.stdout.strip():
            return False
        result = self._run(["commit", "-m", message])
        if result.returncode != 0:
            logger.warning(f"Git commit failed: {result.stderr.strip()}")
            return False
        logger.info("Committed implementation changes to git.")
        return True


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
    rollback: Optional[Dict[str, Any]] = None
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    raw_response: Optional[str] = None


class ImplementationEngine:
    """Generate and optionally apply code changes for tasks."""

    def __init__(
        self,
        hub: Optional[Any] = None,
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
        repo_root = Path(os.getenv("AAS_REPO_ROOT", ".")).resolve()
        self.git_safety = GitSafety(
            repo_root,
            enabled=_env_flag("AAS_GIT_SAFETY_ENABLED", False),
            create_branch=_env_flag("AAS_GIT_SAFETY_CREATE_BRANCH", True),
            commit=_env_flag("AAS_GIT_SAFETY_COMMIT", False),
            branch_prefix=os.getenv("AAS_GIT_SAFETY_BRANCH_PREFIX", "aas/implement"),
            branch_name=os.getenv("AAS_GIT_SAFETY_BRANCH"),
            commit_message=os.getenv("AAS_GIT_SAFETY_COMMIT_MESSAGE"),
        )

    def _commit_message(self, request: ImplementationRequest) -> str:
        if self.git_safety.commit_message:
            return self.git_safety.commit_message
        label = request.task_id or request.title
        return f"AAS implement {label}"

    def _maybe_commit(
        self, request: ImplementationRequest, apply_results: List[ApplyResult]
    ) -> None:
        if request.dry_run or not request.apply_changes:
            return
        if any(not result.success for result in apply_results):
            return
        paths = [
            result.path
            for result in apply_results
            if result.success and result.action in {"created", "modified"}
        ]
        if not paths:
            return
        if not self.git_safety.stage_files(paths):
            return
        self.git_safety.commit_changes(self._commit_message(request))

    def _rollback_apply_results(
        self, apply_results: List[ApplyResult]
    ) -> Dict[str, Any]:
        restored: List[str] = []
        removed: List[str] = []
        errors: List[str] = []

        for result in apply_results:
            if not result.success:
                continue
            path = Path(result.path)
            if result.backup_path:
                backup_path = Path(result.backup_path)
                if not backup_path.exists():
                    errors.append(f"Missing backup for {result.path}")
                    continue
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(backup_path, path)
                    restored.append(result.path)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"Failed to restore {result.path}: {exc}")
            elif result.action == "created":
                try:
                    if path.exists():
                        path.unlink()
                        removed.append(result.path)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"Failed to remove {result.path}: {exc}")

        return {"restored": restored, "removed": removed, "errors": errors}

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
        rollback_summary = None
        if request.apply_changes:
            if not request.dry_run:
                self.git_safety.ensure_branch(request.task_id, request.title)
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
            if (
                not request.dry_run
                and _env_flag("AAS_IMPLEMENT_ROLLBACK_ON_FAIL", False)
                and any(not result.success for result in apply_results)
            ):
                rollback_summary = self._rollback_apply_results(apply_results)
                if rollback_summary.get("errors"):
                    logger.warning(
                        "Rollback completed with errors: "
                        f"{rollback_summary['errors']}"
                    )
            if not rollback_summary:
                self._maybe_commit(request, apply_results)
        else:
            logger.info("ImplementationEngine apply disabled; skipping file writes.")

        return ImplementationResult(
            task_id=request.task_id,
            success=True,
            summary=generated.summary,
            files=files,
            apply_results=[result.__dict__ for result in apply_results],
            rollback=rollback_summary,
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

    def _load_batch_responses(
        self,
        batch_id: str,
        *,
        responses: Optional[Dict[str, str]] = None,
        results_path: Optional[str] = None,
    ) -> Dict[str, str]:
        if responses is not None:
            return dict(responses)
        if results_path:
            path = Path(results_path)
        else:
            path = Path("artifacts/batch/results") / f"{batch_id}_processed.json"
        if not path.exists():
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Failed to parse batch results {path}: {exc}")
            return {}
        responses_payload = payload.get("responses") or {}
        if not isinstance(responses_payload, dict):
            return {}
        return {
            str(task_id): str(response)
            for task_id, response in responses_payload.items()
            if response is not None
        }

    def process_batch(
        self,
        batch_id: str,
        *,
        responses: Optional[Dict[str, str]] = None,
        results_path: Optional[str] = None,
        apply_changes: Optional[bool] = None,
        dry_run: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Process a completed batch and trigger implementations."""
        response_map = self._load_batch_responses(
            batch_id, responses=responses, results_path=results_path
        )
        if not response_map:
            return {
                "batch_id": batch_id,
                "success_count": 0,
                "failure_count": 0,
                "results": [],
                "errors": ["No batch responses found"],
            }

        tasks: List[Dict[str, Any]] = []
        for task_id, response in response_map.items():
            title = task_id
            description = response or ""
            if self.hub is not None:
                task_manager = getattr(self.hub, "tasks", None)
                if task_manager is not None:
                    task_status = task_manager.get_task_status(task_id)
                    if not task_status.get("error"):
                        title = task_status.get("title") or title
                        task_description = task_status.get("description") or ""
                        if task_description and response:
                            description = (
                                f"{task_description}\n\nBatch analysis:\n{response}"
                            )
                        elif task_description:
                            description = task_description

            tasks.append(
                {
                    "id": task_id,
                    "title": title,
                    "description": description,
                    "context": {"batch_id": batch_id, "task_id": task_id},
                }
            )

        results = self.implement_tasks(
            tasks,
            apply_changes=apply_changes,
            dry_run=dry_run,
        )
        success_count = sum(1 for r in results if r.success)
        failure_count = len(results) - success_count
        return {
            "batch_id": batch_id,
            "success_count": success_count,
            "failure_count": failure_count,
            "results": [r.__dict__ for r in results],
        }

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
