from __future__ import annotations

import asyncio
import json
import os
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from loguru import logger

from core.db_models import Quest, Task, TaskStatus


@dataclass
class IntegrationRun:
    goal: str
    quest_id: Optional[str]
    task_ids: List[str]
    batch_id: Optional[str] = None
    errors: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "goal": self.goal,
            "quest_id": self.quest_id,
            "task_ids": list(self.task_ids),
            "batch_id": self.batch_id,
            "errors": list(self.errors),
        }


@dataclass
class BatchWorkflowResult:
    clear_result: Dict[str, Any] = field(default_factory=dict)
    recycle_stats: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "clear_result": dict(self.clear_result),
            "recycle_stats": dict(self.recycle_stats),
            "errors": list(self.errors),
        }


@dataclass
class QuestBatchRun:
    quest_id: str
    task_ids: List[str]
    batch_id: Optional[str] = None
    errors: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "quest_id": self.quest_id,
            "task_ids": list(self.task_ids),
            "batch_id": self.batch_id,
            "errors": list(self.errors),
        }


class PipelineStatus(Enum):
    QUEUED = "queued"
    DECOMPOSING = "decomposing"
    BATCHING = "batching"
    WAITING = "waiting"
    IMPLEMENTING = "implementing"
    VALIDATING = "validating"
    DEPLOYING = "deploying"
    NOTIFYING = "notifying"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"


@dataclass
class StageResult:
    stage: str
    status: str
    output: Any = None
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    next_stage: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "status": self.status,
            "output": self.output,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "metrics": dict(self.metrics),
            "next_stage": self.next_stage,
        }

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "StageResult":
        return cls(
            stage=payload.get("stage", ""),
            status=payload.get("status", "unknown"),
            output=payload.get("output"),
            errors=list(payload.get("errors", [])),
            warnings=list(payload.get("warnings", [])),
            metrics=dict(payload.get("metrics", {})),
            next_stage=payload.get("next_stage"),
        )


@dataclass
class PipelineRun:
    run_id: str
    goal: str
    status: PipelineStatus
    current_stage: str
    progress: float = 0.0
    quest_id: Optional[str] = None
    task_ids: List[str] = field(default_factory=list)
    batch_ids: List[str] = field(default_factory=list)
    error: Optional[str] = None
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    stage_results: List[StageResult] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "goal": self.goal,
            "status": self.status.value,
            "current_stage": self.current_stage,
            "progress": self.progress,
            "quest_id": self.quest_id,
            "task_ids": list(self.task_ids),
            "batch_ids": list(self.batch_ids),
            "error": self.error,
            "errors": list(self.errors),
            "metadata": dict(self.metadata),
            "stage_results": [result.as_dict() for result in self.stage_results],
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "PipelineRun":
        status_value = payload.get("status", PipelineStatus.QUEUED.value)
        try:
            status = PipelineStatus(status_value)
        except Exception:
            status = PipelineStatus.QUEUED
        errors = list(payload.get("errors", []))
        error = payload.get("error")
        if error and not errors:
            errors = [error]
        if errors and not error:
            error = errors[0]
        return cls(
            run_id=str(payload.get("run_id", "")),
            goal=str(payload.get("goal", "")),
            status=status,
            current_stage=str(payload.get("current_stage", "")),
            progress=float(payload.get("progress", 0.0)),
            quest_id=payload.get("quest_id"),
            task_ids=list(payload.get("task_ids", [])),
            batch_ids=list(payload.get("batch_ids", [])),
            error=error,
            errors=errors,
            metadata=dict(payload.get("metadata", {})),
            stage_results=[
                StageResult.from_dict(item)
                for item in payload.get("stage_results", [])
                if isinstance(item, dict)
            ],
            started_at=float(payload.get("started_at", time.time())),
            completed_at=payload.get("completed_at"),
        )


class IntegrationEngine:
    """
    Glue layer for the automation pipeline.

    Starts with goal decomposition and optional batch submission, leaving
    implementation and validation stages to downstream components.
    """

    def __init__(self, hub: Any) -> None:
        self.hub = hub
        self.pipeline_runs: Dict[str, PipelineRun] = {}
        self.stage_handlers: Dict[str, Callable[[PipelineRun], Any]] = {}
        self._pipeline_dir = Path("artifacts/automation/pipelines")
        self._register_default_stage_handlers()

    async def run_pipeline(
        self,
        goal: str,
        *,
        priority: str = "medium",
        task_type: str = "feature",
        batch: bool = True,
        wait_for_batch: bool = False,
        poll_interval_s: float = 300.0,
        timeout_s: float = 3600.0,
        implement: bool = False,
        validate: bool = False,
        deploy: bool = False,
        notify: bool = False,
        dry_run: bool = False,
    ) -> PipelineRun:
        total_steps = (
            2
            + (1 if wait_for_batch else 0)
            + (1 if implement else 0)
            + (1 if validate else 0)
            + (1 if deploy else 0)
            + (1 if notify else 0)
        )
        run = PipelineRun(
            run_id=uuid.uuid4().hex,
            goal=goal,
            status=PipelineStatus.QUEUED,
            current_stage="queued",
        )
        run.metadata.update(
            {
                "priority": priority,
                "task_type": task_type,
                "batch": batch,
                "wait_for_batch": wait_for_batch,
                "poll_interval_s": poll_interval_s,
                "timeout_s": timeout_s,
                "implement": implement,
                "validate": validate,
                "deploy": deploy,
                "notify": notify,
            }
        )
        self.pipeline_runs[run.run_id] = run
        self._persist_pipeline_run(run)
        await self._emit_event(
            "integration.pipeline.started",
            {"run_id": run.run_id, "goal": goal},
        )

        if dry_run:
            run.metadata["dry_run"] = True
            run.stage_results = self._build_dry_run_results(
                batch=batch,
                wait_for_batch=wait_for_batch,
                implement=implement,
                validate=validate,
                deploy=deploy,
                notify=notify,
            )
            run.status = PipelineStatus.COMPLETED
            run.current_stage = "dry-run"
            run.completed_at = time.time()
            self._update_progress(run, total_steps, total_steps)
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.completed",
                {"run_id": run.run_id, "status": run.status.value},
            )
            return run

        completed_steps = 0

        run.status = PipelineStatus.DECOMPOSING
        run.current_stage = "decompose"
        decompose_result = await self._run_decompose_stage(run)
        run.stage_results.append(decompose_result)
        completed_steps += 1
        self._update_progress(run, completed_steps, total_steps)
        self._persist_pipeline_run(run)
        await self._emit_event(
            "integration.pipeline.stage.completed",
            {
                "run_id": run.run_id,
                "stage": "decompose",
                "status": decompose_result.status,
            },
        )

        if decompose_result.status == "failed":
            run.status = PipelineStatus.FAILED
            run.current_stage = "failed"
            if decompose_result.errors:
                self._append_run_errors(run, decompose_result.errors)
            run.completed_at = time.time()
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.completed",
                {"run_id": run.run_id, "status": run.status.value},
            )
            return run

        run.status = PipelineStatus.BATCHING
        run.current_stage = "batch"
        batch_result = await self._run_batch_stage(run)
        run.stage_results.append(batch_result)
        completed_steps += 1
        self._update_progress(run, completed_steps, total_steps)
        self._persist_pipeline_run(run)
        await self._emit_event(
            "integration.pipeline.stage.completed",
            {
                "run_id": run.run_id,
                "stage": "batch",
                "status": batch_result.status,
            },
        )

        if batch_result.status == "failed":
            run.status = PipelineStatus.FAILED
            run.current_stage = "failed"
            if batch_result.errors:
                self._append_run_errors(run, batch_result.errors)
            run.completed_at = time.time()
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.completed",
                {"run_id": run.run_id, "status": run.status.value},
            )
            return run

        if wait_for_batch:
            run.status = PipelineStatus.WAITING
            run.current_stage = "wait"
            wait_result = await self._invoke_stage_handler("wait", run)
            if wait_result is None:
                wait_result = await self._run_wait_stage(run)

            run.stage_results.append(wait_result)
            completed_steps += 1
            self._update_progress(run, completed_steps, total_steps)
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.stage.completed",
                {
                    "run_id": run.run_id,
                    "stage": "wait",
                    "status": wait_result.status,
                },
            )

            if wait_result.status == "failed":
                run.status = PipelineStatus.FAILED
                run.current_stage = "failed"
                if wait_result.errors:
                    self._append_run_errors(run, wait_result.errors)
                run.completed_at = time.time()
                self._persist_pipeline_run(run)
                await self._emit_event(
                    "integration.pipeline.completed",
                    {"run_id": run.run_id, "status": run.status.value},
                )
                return run

        if implement:
            run.status = PipelineStatus.IMPLEMENTING
            run.current_stage = "implement"
            implement_result = await self._invoke_stage_handler("implement", run)
            if implement_result is None:
                implement_result = await self._run_implement_stage(run)
            run.stage_results.append(implement_result)
            completed_steps += 1
            self._update_progress(run, completed_steps, total_steps)
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.stage.completed",
                {
                    "run_id": run.run_id,
                    "stage": "implement",
                    "status": implement_result.status,
                },
            )

            if implement_result.status == "failed":
                run.status = PipelineStatus.FAILED
                run.current_stage = "failed"
                if implement_result.errors:
                    self._append_run_errors(run, implement_result.errors)
                run.completed_at = time.time()
                self._persist_pipeline_run(run)
                await self._emit_event(
                    "integration.pipeline.completed",
                    {"run_id": run.run_id, "status": run.status.value},
                )
                return run

        if validate:
            run.status = PipelineStatus.VALIDATING
            run.current_stage = "validate"
            validate_result = await self._invoke_stage_handler("validate", run)
            if validate_result is None:
                validate_result = StageResult(stage="validate", status="skipped")
                validate_result.warnings.append("No validate handler registered.")
            run.stage_results.append(validate_result)
            completed_steps += 1
            self._update_progress(run, completed_steps, total_steps)
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.stage.completed",
                {
                    "run_id": run.run_id,
                    "stage": "validate",
                    "status": validate_result.status,
                },
            )

            if validate_result.status == "failed":
                run.status = PipelineStatus.FAILED
                run.current_stage = "failed"
                if validate_result.errors:
                    self._append_run_errors(run, validate_result.errors)
                run.completed_at = time.time()
                self._persist_pipeline_run(run)
                await self._emit_event(
                    "integration.pipeline.completed",
                    {"run_id": run.run_id, "status": run.status.value},
                )
                return run

        if deploy:
            run.status = PipelineStatus.DEPLOYING
            run.current_stage = "deploy"
            deploy_result = await self._invoke_stage_handler("deploy", run)
            if deploy_result is None:
                deploy_result = StageResult(stage="deploy", status="skipped")
                deploy_result.warnings.append("No deploy handler registered.")
            run.stage_results.append(deploy_result)
            completed_steps += 1
            self._update_progress(run, completed_steps, total_steps)
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.stage.completed",
                {
                    "run_id": run.run_id,
                    "stage": "deploy",
                    "status": deploy_result.status,
                },
            )

            if deploy_result.status == "failed":
                run.status = PipelineStatus.FAILED
                run.current_stage = "failed"
                if deploy_result.errors:
                    self._append_run_errors(run, deploy_result.errors)
                run.completed_at = time.time()
                self._persist_pipeline_run(run)
                await self._emit_event(
                    "integration.pipeline.completed",
                    {"run_id": run.run_id, "status": run.status.value},
                )
                return run

        if notify:
            run.status = PipelineStatus.NOTIFYING
            run.current_stage = "notify"
            notify_result = await self._invoke_stage_handler("notify", run)
            if notify_result is None:
                notify_result = StageResult(stage="notify", status="skipped")
                notify_result.warnings.append("No notify handler registered.")
            run.stage_results.append(notify_result)
            completed_steps += 1
            self._update_progress(run, completed_steps, total_steps)
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.stage.completed",
                {
                    "run_id": run.run_id,
                    "stage": "notify",
                    "status": notify_result.status,
                },
            )

            if notify_result.status == "failed":
                run.status = PipelineStatus.FAILED
                run.current_stage = "failed"
                if notify_result.errors:
                    self._append_run_errors(run, notify_result.errors)
                run.completed_at = time.time()
                self._persist_pipeline_run(run)
                await self._emit_event(
                    "integration.pipeline.completed",
                    {"run_id": run.run_id, "status": run.status.value},
                )
                return run

        run.status = PipelineStatus.COMPLETED
        run.current_stage = "completed"
        run.completed_at = time.time()
        self._update_progress(run, total_steps, total_steps)
        self._persist_pipeline_run(run)
        await self._emit_event(
            "integration.pipeline.completed",
            {"run_id": run.run_id, "status": run.status.value},
        )
        return run

    async def resume_pipeline(
        self, run_id: str, *, force: bool = False
    ) -> Optional[PipelineRun]:
        run = self.get_pipeline_run(run_id)
        if not run:
            return None

        if run.status == PipelineStatus.COMPLETED and not force:
            return run

        if run.status == PipelineStatus.FAILED and not force:
            return run

        run.completed_at = None
        metadata = run.metadata or {}
        total_steps = self._total_steps_from_metadata(metadata)

        stage_plan = [
            ("decompose", PipelineStatus.DECOMPOSING),
            ("batch", PipelineStatus.BATCHING),
        ]
        if metadata.get("wait_for_batch"):
            stage_plan.append(("wait", PipelineStatus.WAITING))
        if metadata.get("implement"):
            stage_plan.append(("implement", PipelineStatus.IMPLEMENTING))
        if metadata.get("validate"):
            stage_plan.append(("validate", PipelineStatus.VALIDATING))
        if metadata.get("deploy"):
            stage_plan.append(("deploy", PipelineStatus.DEPLOYING))
        if metadata.get("notify"):
            stage_plan.append(("notify", PipelineStatus.NOTIFYING))

        for stage, status in stage_plan:
            if stage == "decompose" and run.quest_id and run.task_ids and not force:
                continue
            if stage == "batch" and run.batch_ids and not force:
                continue
            existing = self._stage_by_name(run, stage)
            if existing and existing.status == "success" and not force:
                continue

            run.status = status
            run.current_stage = stage

            if stage == "decompose":
                result = await self._run_decompose_stage(run)
            elif stage == "batch":
                result = await self._run_batch_stage(run)
            elif stage == "wait":
                result = await self._invoke_stage_handler(stage, run)
                if result is None:
                    result = await self._run_wait_stage(run)
            elif stage == "implement":
                result = await self._invoke_stage_handler(stage, run)
                if result is None:
                    result = await self._run_implement_stage(run)
            elif stage == "validate":
                result = await self._invoke_stage_handler(stage, run)
                if result is None:
                    result = StageResult(stage=stage, status="skipped")
                    result.warnings.append("No validate handler registered.")
            elif stage == "deploy":
                result = await self._invoke_stage_handler(stage, run)
                if result is None:
                    result = StageResult(stage=stage, status="skipped")
                    result.warnings.append("No deploy handler registered.")
            elif stage == "notify":
                result = await self._invoke_stage_handler(stage, run)
                if result is None:
                    result = StageResult(stage=stage, status="skipped")
                    result.warnings.append("No notify handler registered.")
            else:
                result = StageResult(stage=stage, status="skipped")
                result.warnings.append("Unknown stage; skipped.")

            self._upsert_stage_result(run, result)
            self._update_progress(run, len(run.stage_results), total_steps)
            self._persist_pipeline_run(run)
            await self._emit_event(
                "integration.pipeline.stage.completed",
                {
                    "run_id": run.run_id,
                    "stage": stage,
                    "status": result.status,
                },
            )

            if result.status == "failed":
                run.status = PipelineStatus.FAILED
                run.current_stage = "failed"
                if result.errors:
                    self._append_run_errors(run, result.errors)
                run.completed_at = time.time()
                self._persist_pipeline_run(run)
                await self._emit_event(
                    "integration.pipeline.completed",
                    {"run_id": run.run_id, "status": run.status.value},
                )
                return run

        run.status = PipelineStatus.COMPLETED
        run.current_stage = "completed"
        run.completed_at = time.time()
        self._update_progress(run, len(run.stage_results), total_steps)
        self._persist_pipeline_run(run)
        await self._emit_event(
            "integration.pipeline.completed",
            {"run_id": run.run_id, "status": run.status.value},
        )
        return run

    async def pause_pipeline(
        self, run_id: str, *, reason: Optional[str] = None
    ) -> Optional[PipelineRun]:
        run = self.get_pipeline_run(run_id)
        if not run:
            return None

        if run.status in {PipelineStatus.COMPLETED, PipelineStatus.FAILED}:
            return run

        run.status = PipelineStatus.PAUSED
        run.current_stage = "paused"
        if reason:
            run.metadata["paused_reason"] = reason
        run.metadata["paused_at"] = time.time()
        self._persist_pipeline_run(run)
        await self._emit_event(
            "integration.pipeline.paused",
            {"run_id": run.run_id, "reason": reason},
        )
        return run

    def register_stage_handler(
        self, stage: str, handler: Callable[[PipelineRun], Any]
    ) -> None:
        self.stage_handlers[stage] = handler

    def _register_default_stage_handlers(self) -> None:
        self.register_stage_handler("validate", self._default_validate_handler)
        self.register_stage_handler("deploy", self._default_deploy_handler)
        self.register_stage_handler("notify", self._default_notify_handler)

    def _default_validate_handler(self, run: PipelineRun) -> StageResult:
        validation = {}
        warnings: List[str] = []
        errors: List[str] = []

        try:
            if hasattr(self.hub, "validate_all"):
                validation = self.hub.validate_all() or {}
            else:
                warnings.append("Hub validate_all not available.")
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))

        if errors:
            return StageResult(
                stage="validate",
                status="failed",
                errors=errors,
                output={"validation": validation},
            )

        if not validation:
            warnings.append("Validation returned no results.")
            status = "partial"
        else:
            failing = [key for key, value in validation.items() if not value]
            if failing:
                warnings.append(f"Validation checks failed: {', '.join(failing)}")
                status = "partial"
            else:
                status = "success"

        return StageResult(
            stage="validate",
            status=status,
            output={"validation": validation},
            warnings=warnings,
        )

    def _default_deploy_handler(self, run: PipelineRun) -> StageResult:
        deploy_dir = Path("artifacts/automation/deployments")
        warnings: List[str] = ["Deployment is a placeholder; record only."]
        errors: List[str] = []
        deploy_record = {
            "run_id": run.run_id,
            "goal": run.goal,
            "task_ids": list(run.task_ids),
            "batch_ids": list(run.batch_ids),
            "status": "noop",
            "recorded_at": time.time(),
        }
        if self._env_flag("AAS_PIPELINE_AUTO_COMPLETE"):
            auto_complete = self._auto_complete_tasks(run)
            deploy_record["auto_complete"] = auto_complete
            if auto_complete.get("failed"):
                warnings.append(
                    f"Auto-complete failed for {len(auto_complete['failed'])} task(s)."
                )
            if auto_complete.get("skipped"):
                warnings.append(f"Auto-complete skipped: {auto_complete['skipped']}")
        else:
            deploy_record["auto_complete"] = {"skipped": "disabled"}
        try:
            deploy_dir.mkdir(parents=True, exist_ok=True)
            record_path = deploy_dir / f"{run.run_id}.json"
            record_path.write_text(
                json.dumps(deploy_record, indent=2, ensure_ascii=True, default=str),
                encoding="utf-8",
            )
            return StageResult(
                stage="deploy",
                status="success",
                output={"record": str(record_path)},
                warnings=warnings,
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))
            return StageResult(
                stage="deploy",
                status="failed",
                errors=errors,
                output=deploy_record,
            )

    def _default_notify_handler(self, run: PipelineRun) -> StageResult:
        notify_dir = Path("artifacts/automation/notifications")
        warnings: List[str] = []
        errors: List[str] = []
        summary = self._build_notification_lines(run)
        text = "\n".join(summary)
        output: Dict[str, Any] = {"summary": summary}
        try:
            notify_dir.mkdir(parents=True, exist_ok=True)
            path = notify_dir / f"{run.run_id}.txt"
            path.write_text(text, encoding="utf-8")
            output["notification"] = str(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Failed to write notification file: {exc}")

        discord_url = self._discord_webhook_url()
        if discord_url:
            try:
                output["discord"] = self._notify_discord(discord_url, text)
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"Discord notification failed: {exc}")
                output["discord"] = {"error": str(exc)}
        else:
            warnings.append("Discord webhook not configured.")
            output["discord"] = {"skipped": "not_configured"}

        webhook_url = self._pipeline_webhook_url()
        if webhook_url:
            payload = {
                "run_id": run.run_id,
                "status": (
                    run.status.value
                    if hasattr(run.status, "value")
                    else str(run.status)
                ),
                "goal": run.goal,
                "quest_id": run.quest_id,
                "task_ids": list(run.task_ids),
                "batch_ids": list(run.batch_ids),
                "summary": summary,
                "text": text,
            }
            try:
                output["webhook"] = self._notify_webhook(webhook_url, payload)
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"Webhook notification failed: {exc}")
                output["webhook"] = {"error": str(exc)}
        else:
            output["webhook"] = {"skipped": "not_configured"}

        linear_result = self._notify_linear(run, text)
        output["linear"] = linear_result
        if linear_result.get("skipped"):
            warnings.append(f"Linear notification skipped: {linear_result['skipped']}")
        if linear_result.get("errors"):
            warnings.extend(linear_result["errors"])

        if errors:
            status = "failed"
        elif warnings:
            status = "partial"
        else:
            status = "success"

        return StageResult(
            stage="notify",
            status=status,
            output=output,
            warnings=warnings,
            errors=errors,
        )

    def get_pipeline_run(self, run_id: str) -> Optional[PipelineRun]:
        run = self.pipeline_runs.get(run_id)
        if run:
            return run
        return self.load_pipeline_run(run_id)

    def list_pipeline_runs(self) -> List[Dict[str, Any]]:
        if not self._pipeline_dir.exists():
            return []
        runs: List[Dict[str, Any]] = []
        for path in sorted(self._pipeline_dir.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            runs.append(
                {
                    "run_id": payload.get("run_id"),
                    "status": payload.get("status"),
                    "goal": payload.get("goal"),
                    "current_stage": payload.get("current_stage"),
                    "progress": payload.get("progress"),
                    "started_at": payload.get("started_at"),
                    "completed_at": payload.get("completed_at"),
                    "path": str(path),
                }
            )
        return runs

    def load_pipeline_run(self, run_id: str) -> Optional[PipelineRun]:
        path = self._pipeline_run_path(run_id)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Failed to load pipeline run {run_id}: {exc}")
            return None
        try:
            return PipelineRun.from_dict(payload)
        except Exception as exc:
            logger.warning(f"Failed to parse pipeline run {run_id}: {exc}")
            return None

    async def _invoke_stage_handler(
        self, stage: str, run: PipelineRun
    ) -> Optional[StageResult]:
        handler = self.stage_handlers.get(stage)
        if not handler:
            return None
        try:
            result = handler(run)
            if asyncio.iscoroutine(result):
                result = await result
            if isinstance(result, StageResult):
                if not result.stage:
                    result.stage = stage
                return result
            if isinstance(result, dict):
                return StageResult(
                    stage=stage,
                    status=result.get("status", "success"),
                    output=result.get("output"),
                    errors=list(result.get("errors", [])),
                    warnings=list(result.get("warnings", [])),
                    metrics=dict(result.get("metrics", {})),
                    next_stage=result.get("next_stage"),
                )
            return StageResult(stage=stage, status="success", output=result)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Stage handler '{stage}' failed: {exc}")
            return StageResult(stage=stage, status="failed", errors=[str(exc)])

    def _pipeline_run_path(self, run_id: str) -> Path:
        return self._pipeline_dir / f"{run_id}.json"

    def _build_dry_run_results(
        self,
        *,
        batch: bool,
        wait_for_batch: bool,
        implement: bool,
        validate: bool,
        deploy: bool,
        notify: bool,
    ) -> List[StageResult]:
        results = [
            StageResult(stage="decompose", status="skipped", warnings=["Dry run"])
        ]
        if batch:
            results.append(
                StageResult(stage="batch", status="skipped", warnings=["Dry run"])
            )
        if wait_for_batch:
            results.append(
                StageResult(stage="wait", status="skipped", warnings=["Dry run"])
            )
        if implement:
            results.append(
                StageResult(stage="implement", status="skipped", warnings=["Dry run"])
            )
        if validate:
            results.append(
                StageResult(stage="validate", status="skipped", warnings=["Dry run"])
            )
        if deploy:
            results.append(
                StageResult(stage="deploy", status="skipped", warnings=["Dry run"])
            )
        if notify:
            results.append(
                StageResult(stage="notify", status="skipped", warnings=["Dry run"])
            )
        return results

    def _persist_pipeline_run(self, run: PipelineRun) -> None:
        try:
            self._pipeline_dir.mkdir(parents=True, exist_ok=True)
            path = self._pipeline_run_path(run.run_id)
            path.write_text(
                json.dumps(run.as_dict(), indent=2, ensure_ascii=True, default=str),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning(f"Failed to persist pipeline run {run.run_id}: {exc}")

    async def run_goal(
        self,
        goal: str,
        *,
        priority: str = "medium",
        task_type: str = "feature",
        batch: bool = False,
    ) -> IntegrationRun:
        errors: List[str] = []
        quest_id: Optional[str] = None
        task_ids: List[str] = []
        batch_id: Optional[str] = None

        try:
            quest_id = await self.hub.tasks.accept_quest(goal, priority, task_type)
        except Exception as exc:  # noqa: BLE001
            logger.error(f"IntegrationEngine failed to accept quest: {exc}")
            errors.append(str(exc))
            return IntegrationRun(
                goal=goal,
                quest_id=None,
                task_ids=[],
                batch_id=None,
                errors=errors,
            )

        try:
            task_ids = [task["id"] for task in self._collect_quest_tasks(quest_id)]
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"IntegrationEngine could not list quest tasks: {exc}")
            errors.append(str(exc))

        if batch and task_ids:
            try:
                tasks = self._collect_quest_tasks(quest_id)
                batch_ids = await self._submit_tasks_for_batch(
                    tasks,
                    description=f"Goal pipeline batch: {goal}",
                )
                batch_id = batch_ids[0] if batch_ids else None
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"IntegrationEngine batch submission failed: {exc}")
                errors.append(str(exc))

        return IntegrationRun(
            goal=goal,
            quest_id=quest_id,
            task_ids=task_ids,
            batch_id=batch_id,
            errors=errors,
        )

    async def run_batch_workflow(
        self,
        *,
        dry_run: bool = False,
        force_recycle: bool = False,
        auto_clear: bool = True,
    ) -> BatchWorkflowResult:
        errors: List[str] = []
        clear_result: Dict[str, Any] = {}
        recycle_stats: Dict[str, Any] = {}

        if auto_clear:
            if not self._has_openai_key():
                warning = "OpenAI key missing; skipped batch auto-clear"
                logger.warning(warning)
                errors.append(warning)
            else:
                try:
                    unified_batch = self._get_unified_batch()
                    if unified_batch is not None:
                        clear_result = await asyncio.to_thread(
                            unified_batch.auto_clear,
                            dry_run=dry_run,
                        )
                    else:
                        from scripts.batch_auto_clear import BatchAutoClear

                        clear_result = await asyncio.to_thread(
                            BatchAutoClear().auto_clear_backlog, dry_run
                        )
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"IntegrationEngine batch auto-clear failed: {exc}")
                    errors.append(str(exc))

        try:
            unified_batch = self._get_unified_batch()
            if unified_batch is not None:
                recycle_stats = await asyncio.to_thread(
                    unified_batch.recycle_results,
                    dry_run=dry_run,
                    force=force_recycle,
                )
            else:
                from scripts.batch_recycler import BatchRecycler

                recycle_stats = await asyncio.to_thread(
                    BatchRecycler().recycle_all_pending,
                    dry_run,
                    force=force_recycle,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"IntegrationEngine batch recycle failed: {exc}")
            errors.append(str(exc))

        return BatchWorkflowResult(
            clear_result=clear_result,
            recycle_stats=recycle_stats,
            errors=errors,
        )

    async def batch_quest(
        self,
        quest_id: str,
        *,
        include_non_queued: bool = False,
        dry_run: bool = False,
        max_tasks: Optional[int] = None,
    ) -> QuestBatchRun:
        errors: List[str] = []

        if not self._has_openai_key():
            errors.append("OpenAI key missing; cannot submit batch")
            return QuestBatchRun(
                quest_id=quest_id, task_ids=[], batch_id=None, errors=errors
            )

        status_filter = None
        if not include_non_queued:
            status_filter = {TaskStatus.QUEUED}

        tasks = self._collect_quest_tasks(
            quest_id, status_filter=status_filter, max_tasks=max_tasks
        )
        task_ids = [task["id"] for task in tasks]
        if not task_ids:
            errors.append("No eligible quest tasks to batch")
            return QuestBatchRun(
                quest_id=quest_id, task_ids=[], batch_id=None, errors=errors
            )

        batch_id: Optional[str] = None
        if dry_run:
            logger.info(
                f"[DRY RUN] Would batch {len(tasks)} task(s) for quest {quest_id}"
            )
        else:
            try:
                batch_ids = await self._submit_tasks_for_batch(
                    tasks,
                    description=f"Quest batch: {quest_id}",
                )
                batch_id = batch_ids[0] if batch_ids else None
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"IntegrationEngine quest batch failed: {exc}")
                errors.append(str(exc))

        return QuestBatchRun(
            quest_id=quest_id, task_ids=task_ids, batch_id=batch_id, errors=errors
        )

    async def _run_decompose_stage(self, run: PipelineRun) -> StageResult:
        result = StageResult(stage="decompose", status="running")
        priority = run.metadata.get("priority", "medium")
        task_type = run.metadata.get("task_type", "feature")
        try:
            quest_id = await self.hub.tasks.accept_quest(run.goal, priority, task_type)
            tasks = self._collect_quest_tasks(quest_id)
            task_ids = [task["id"] for task in tasks]
            run.quest_id = quest_id
            run.task_ids = task_ids
            result.output = {
                "quest_id": quest_id,
                "task_ids": task_ids,
            }
            if task_ids:
                result.status = "success"
                result.next_stage = "batch"
            else:
                result.status = "partial"
                result.warnings.append("No tasks created during decomposition.")
        except Exception as exc:  # noqa: BLE001
            logger.error(f"IntegrationEngine pipeline decomposition failed: {exc}")
            result.status = "failed"
            result.errors.append(str(exc))
            self._append_run_errors(run, [str(exc)])
        return result

    async def _run_batch_stage(self, run: PipelineRun) -> StageResult:
        result = StageResult(stage="batch", status="running")
        batch_enabled = bool(run.metadata.get("batch", True))
        if not batch_enabled:
            result.status = "skipped"
            result.warnings.append("Batch submission disabled.")
            return result

        if not run.task_ids:
            result.status = "skipped"
            result.warnings.append("No tasks available for batch submission.")
            return result

        if not self._has_openai_key():
            result.status = "skipped"
            result.warnings.append("OpenAI key missing; skipped batch submission.")
            return result

        try:
            batch_manager = getattr(self.hub, "batch_manager", None)
        except Exception as exc:  # noqa: BLE001
            result.status = "skipped"
            result.warnings.append(f"Batch manager unavailable: {exc}")
            return result

        if batch_manager is None:
            result.status = "skipped"
            result.warnings.append("Batch manager unavailable.")
            return result

        if hasattr(batch_manager, "client") and batch_manager.client is None:
            result.status = "skipped"
            result.warnings.append(
                "OpenAI client unavailable; skipped batch submission."
            )
            return result

        try:
            try:
                self.hub.tasks.batch_manager = batch_manager
            except Exception:
                pass
            if hasattr(self.hub.tasks, "batch_analyze_specific_tasks"):
                batch_info = await self.hub.tasks.batch_analyze_specific_tasks(
                    run.task_ids
                )
                batch_id = batch_info.get("batch_id")
                run.batch_ids = [batch_id] if batch_id else []
                result.output = batch_info
                skipped_reason = batch_info.get("skipped_reason")
                if skipped_reason:
                    result.status = "skipped"
                    result.warnings.append(skipped_reason)
                elif batch_id:
                    result.status = "success"
                else:
                    result.status = "partial"
                    result.errors.extend(batch_info.get("errors", []))
            else:
                tasks = self._collect_quest_tasks(run.quest_id)
                if hasattr(batch_manager, "supports_batch_api"):
                    if not batch_manager.supports_batch_api():
                        result.status = "skipped"
                        result.warnings.append(
                            "Batch API not supported for configured OpenAI base URL."
                        )
                        result.output = {"skipped": True}
                        result.errors = []
                        run.batch_ids = []
                    else:
                        batch_ids = await self._submit_tasks_for_batch(
                            tasks,
                            description=f"Pipeline batch run {run.run_id}",
                        )
                        run.batch_ids = batch_ids
                        result.output = {
                            "batch_ids": batch_ids,
                            "batch_id": batch_ids[0] if batch_ids else None,
                        }
                        result.status = "success" if batch_ids else "partial"
                else:
                    batch_ids = await self._submit_tasks_for_batch(
                        tasks,
                        description=f"Pipeline batch run {run.run_id}",
                    )
                    run.batch_ids = batch_ids
                    result.output = {
                        "batch_ids": batch_ids,
                        "batch_id": batch_ids[0] if batch_ids else None,
                    }
                    result.status = "success" if batch_ids else "partial"
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"IntegrationEngine batch stage failed: {exc}")
            result.status = "failed"
            result.errors.append(str(exc))
            self._append_run_errors(run, [str(exc)])
        return result

    async def _run_wait_stage(self, run: PipelineRun) -> StageResult:
        result = StageResult(stage="wait", status="running")
        if not run.batch_ids:
            result.status = "skipped"
            result.warnings.append("No batch IDs available for polling.")
            return result

        if not self._has_openai_key():
            result.status = "skipped"
            result.warnings.append("OpenAI key missing; cannot poll batches.")
            return result

        poll_interval_s = run.metadata.get("poll_interval_s", 300.0)
        timeout_s = run.metadata.get("timeout_s", 3600.0)
        if poll_interval_s is None:
            poll_interval_s = 300.0
        else:
            poll_interval_s = float(poll_interval_s)
        if timeout_s is None:
            timeout_s = 3600.0
        else:
            timeout_s = float(timeout_s)

        wait_summaries: List[Dict[str, Any]] = []
        for batch_id in run.batch_ids:
            wait_summaries.append(
                await self._poll_batch_status(
                    batch_id,
                    poll_interval_s=poll_interval_s,
                    timeout_s=timeout_s,
                )
            )
        retrievals = []
        for summary in wait_summaries:
            status = summary.get("status") or {}
            batch_id = summary.get("batch_id")
            if status.get("status") == "completed" and batch_id:
                retrievals.append(await self._ensure_batch_results(batch_id))
        result.output = {
            "batches": wait_summaries,
            "retrievals": retrievals,
        }
        if any(summary.get("error") for summary in wait_summaries):
            result.status = "failed"
            result.errors.extend(
                [summary["error"] for summary in wait_summaries if summary.get("error")]
            )
        elif any(summary.get("timed_out") for summary in wait_summaries):
            result.status = "partial"
            result.warnings.append("One or more batches timed out.")
        elif any(
            (summary.get("status") or {}).get("status") in {"failed", "expired"}
            for summary in wait_summaries
        ):
            result.status = "failed"
            result.errors.append("One or more batches failed.")
        else:
            result.status = "success"
        return result

    async def _run_implement_stage(self, run: PipelineRun) -> StageResult:
        result = StageResult(stage="implement", status="running")
        if not run.batch_ids:
            result.status = "skipped"
            result.warnings.append("No batch IDs available for implementation.")
            return result

        try:
            from scripts.batch_implementer import BatchImplementer

            implementer = BatchImplementer()
            summaries = []
            missing_results = []
            report_paths = []
            retrievals = []
            for batch_id in run.batch_ids:
                retrieval = await self._ensure_processed_results(
                    batch_id, task_ids=run.task_ids
                )
                retrievals.append(retrieval)
                if not retrieval.get("path"):
                    missing_results.append(batch_id)
                    continue
                analysis = implementer.analyze_batch_results(batch_id)
                summaries.append(
                    {
                        "batch_id": batch_id,
                        "create_count": len(analysis.get("create", [])),
                        "update_count": len(analysis.get("update", [])),
                        "manual_review_count": len(analysis.get("manual_review", [])),
                    }
                )
                report = implementer.generate_implementation_report(batch_id)
                report_paths.append(
                    self._write_implementation_report(run.run_id, batch_id, report)
                )
            result.output = {
                "summaries": summaries,
                "missing_results": missing_results,
                "retrievals": retrievals,
                "report_paths": report_paths,
            }
            if missing_results:
                result.status = "partial"
                result.warnings.append(
                    "Processed batch results missing for one or more batches."
                )
            else:
                result.status = "success"
        except Exception as exc:  # noqa: BLE001
            result.status = "failed"
            result.errors.append(str(exc))
            self._append_run_errors(run, [str(exc)])
        return result

    def _collect_quest_tasks(
        self,
        quest_id: Optional[str],
        *,
        status_filter: Optional[set[TaskStatus]] = None,
        max_tasks: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        if not quest_id:
            return []
        with self.hub.db.get_session() as session:
            query = session.query(Task).filter(Task.quest_id == quest_id)
            if status_filter:
                query = query.filter(Task.status.in_(list(status_filter)))
            query = query.order_by(Task.id)
            if max_tasks is not None:
                query = query.limit(max_tasks)
            rows = query.all()
        tasks: List[Dict[str, Any]] = []
        for row in rows:
            priority = getattr(row.priority, "value", str(row.priority))
            status = getattr(row.status, "value", str(row.status))
            tasks.append(
                {
                    "id": row.id,
                    "quest_id": row.quest_id,
                    "title": row.title,
                    "description": row.description or "",
                    "priority": priority,
                    "status": status,
                    "dependencies": list(row.dependencies or []),
                    "tags": list(row.tags or []),
                    "artifacts_path": row.artifacts_path,
                }
            )
        return tasks

    def _has_openai_key(self) -> bool:
        try:
            key = self.hub.config.openai_api_key.get_secret_value()
        except Exception:
            key = ""
        batch_key = os.getenv("OPENAI_BATCH_API_KEY", "")
        return bool(
            (key and key != "placeholder") or (batch_key and batch_key != "placeholder")
        )

    def _env_flag(self, key: str) -> bool:
        value = os.getenv(key, "")
        return value.strip().lower() in {"1", "true", "yes", "on"}

    def _discord_webhook_url(self) -> Optional[str]:
        url = os.getenv("AAS_DISCORD_WEBHOOK") or os.getenv("AAS_DISCORD_WEBHOOK_URL")
        if not url:
            return None
        url = url.strip()
        return url or None

    def _pipeline_webhook_url(self) -> Optional[str]:
        url = os.getenv("AAS_PIPELINE_WEBHOOK_URL") or os.getenv("AAS_WEBHOOK_URL")
        if not url:
            return None
        url = url.strip()
        return url or None

    def _build_notification_lines(self, run: PipelineRun) -> List[str]:
        status_value = (
            run.status.value if hasattr(run.status, "value") else str(run.status)
        )
        lines = [
            "Pipeline Notification",
            f"Run ID: {run.run_id}",
            f"Status: {status_value}",
            f"Goal: {run.goal}",
            f"Quest ID: {run.quest_id or '-'}",
            f"Tasks: {', '.join(run.task_ids) if run.task_ids else '-'}",
            f"Batches: {', '.join(run.batch_ids) if run.batch_ids else '-'}",
        ]
        if run.stage_results:
            lines.append("Stages:")
            for result in run.stage_results:
                lines.append(f"- {result.stage}: {result.status}")
        if run.error:
            lines.append(f"Error: {run.error}")
        return lines

    def _notify_discord(self, webhook_url: str, text: str) -> Dict[str, Any]:
        max_len = 1900
        content = text
        if len(content) > max_len:
            content = f"{content[:max_len]}... (truncated)"
        payload = {"content": content}
        data = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        request = urllib.request.Request(
            webhook_url, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            status = getattr(response, "status", response.getcode())
        return {"delivered": True, "status_code": status}

    def _notify_webhook(
        self, webhook_url: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        data = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        request = urllib.request.Request(
            webhook_url, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            status = getattr(response, "status", response.getcode())
        return {"delivered": True, "status_code": status}

    def _collect_linear_issue_ids(self, run: PipelineRun) -> List[str]:
        issue_ids: List[str] = []
        try:
            with self.hub.db.get_session() as session:
                if run.task_ids:
                    rows = (
                        session.query(Task)
                        .filter(Task.id.in_(list(run.task_ids)))
                        .all()
                    )
                    for row in rows:
                        if row.linear_issue_id:
                            issue_ids.append(row.linear_issue_id)
                if run.quest_id:
                    quest = (
                        session.query(Quest).filter(Quest.id == run.quest_id).first()
                    )
                    if quest and quest.linear_issue_id:
                        issue_ids.append(quest.linear_issue_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Linear issue lookup failed: {exc}")
            return []
        seen: set[str] = set()
        unique: List[str] = []
        for issue_id in issue_ids:
            if issue_id and issue_id not in seen:
                seen.add(issue_id)
                unique.append(issue_id)
        return unique

    def _notify_linear(self, run: PipelineRun, text: str) -> Dict[str, Any]:
        config = getattr(self.hub, "config", None)
        if not config or not config.linear_api_key or not config.linear_team_id:
            return {"attempted": 0, "commented": 0, "skipped": "not_configured"}

        issue_ids = self._collect_linear_issue_ids(run)
        if not issue_ids:
            return {"attempted": 0, "commented": 0, "skipped": "no_issues"}

        try:
            from core.adapter_linear import LinearSync
        except Exception as exc:  # noqa: BLE001
            return {
                "attempted": 0,
                "commented": 0,
                "errors": [f"Linear adapter import failed: {exc}"],
            }

        linear = LinearSync(config.linear_api_key)
        errors: List[str] = []
        commented = 0
        for issue_id in issue_ids:
            try:
                if linear.add_comment(issue_id, text):
                    commented += 1
                else:
                    errors.append(f"Linear comment failed for {issue_id}")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"Linear comment failed for {issue_id}: {exc}")
        return {
            "attempted": len(issue_ids),
            "commented": commented,
            "errors": errors,
        }

    def _auto_complete_tasks(self, run: PipelineRun) -> Dict[str, Any]:
        if not run.task_ids:
            return {"completed": [], "failed": [], "skipped": "no_tasks"}

        task_manager = getattr(self.hub, "tasks", None)
        if not task_manager or not hasattr(task_manager, "complete_task"):
            return {"completed": [], "failed": [], "skipped": "task_manager_missing"}

        completed: List[str] = []
        failed: List[Dict[str, str]] = []
        for task_id in run.task_ids:
            try:
                ok = task_manager.complete_task(task_id)
                if ok:
                    completed.append(task_id)
                else:
                    failed.append(
                        {"task_id": task_id, "error": "complete_task returned False"}
                    )
            except Exception as exc:  # noqa: BLE001
                failed.append({"task_id": task_id, "error": str(exc)})
        return {"completed": completed, "failed": failed}

    async def _emit_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if not getattr(self.hub, "events", None):
            return
        await self.hub.events.publish(
            event_type,
            payload,
            source_component="integration_engine",
        )

    def _append_run_errors(self, run: PipelineRun, errors: List[str]) -> None:
        for message in errors:
            if message and message not in run.errors:
                run.errors.append(message)
        if errors and not run.error:
            for message in errors:
                if message:
                    run.error = message
                    break

    def _stage_by_name(self, run: PipelineRun, stage: str) -> Optional[StageResult]:
        for result in run.stage_results:
            if result.stage == stage:
                return result
        return None

    def _upsert_stage_result(self, run: PipelineRun, result: StageResult) -> None:
        for index, existing in enumerate(run.stage_results):
            if existing.stage == result.stage:
                run.stage_results[index] = result
                return
        run.stage_results.append(result)

    def _total_steps_from_metadata(self, metadata: Dict[str, Any]) -> int:
        return (
            2
            + (1 if metadata.get("wait_for_batch") else 0)
            + (1 if metadata.get("implement") else 0)
            + (1 if metadata.get("validate") else 0)
            + (1 if metadata.get("deploy") else 0)
            + (1 if metadata.get("notify") else 0)
        )

    def _update_progress(self, run: PipelineRun, completed: int, total: int) -> None:
        if total <= 0:
            run.progress = 0.0
            return
        run.progress = min(1.0, completed / total)

    async def _poll_batch_status(
        self,
        batch_id: str,
        *,
        poll_interval_s: float,
        timeout_s: float,
    ) -> Dict[str, Any]:
        start = time.monotonic()
        last_status: Optional[Dict[str, Any]] = None
        terminal = {"completed", "failed", "expired", "canceled", "cancelled"}

        while True:
            try:
                unified_batch = self._get_unified_batch()
                if unified_batch is not None:
                    monitor_result = await unified_batch.monitor_batch(batch_id)
                    raw_status = monitor_result.get("raw")
                    if isinstance(raw_status, dict):
                        last_status = raw_status
                    else:
                        last_status = {
                            "id": batch_id,
                            "status": monitor_result.get("status", "unknown"),
                            "request_counts": monitor_result.get("request_counts", {}),
                            "metadata": monitor_result.get("metadata", {}),
                        }
                else:
                    last_status = self.hub.batch_manager.get_batch_status(batch_id)
            except Exception as exc:  # noqa: BLE001
                return {"batch_id": batch_id, "error": str(exc), "status": last_status}

            state = (last_status or {}).get("status")
            if state in terminal:
                return {"batch_id": batch_id, "status": last_status}

            if timeout_s is not None and (time.monotonic() - start) >= timeout_s:
                return {
                    "batch_id": batch_id,
                    "status": last_status,
                    "timed_out": True,
                }

            await asyncio.sleep(poll_interval_s)

    async def _ensure_batch_results(self, batch_id: str) -> Dict[str, Any]:
        result_path = self._batch_results_path(batch_id)
        if result_path.exists():
            return {
                "batch_id": batch_id,
                "retrieved": False,
                "path": str(result_path),
                "status": "cached",
            }
        return await self._retrieve_batch_results(batch_id)

    async def _ensure_processed_results(
        self, batch_id: str, task_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        result_path = self._batch_processed_path(batch_id)
        if result_path.exists():
            return {
                "batch_id": batch_id,
                "retrieved": False,
                "path": str(result_path),
                "status": "cached",
            }
        try:
            from core.presets import batch_bundle

            context = batch_bundle.create_context(
                config=self.hub.config,
                batch_manager=self.hub.batch_manager,
            )
            details = batch_bundle.get_batch_details(context, batch_id)
            status = details.get("status")
            if status != "completed":
                return {
                    "batch_id": batch_id,
                    "retrieved": False,
                    "status": status,
                }
            output_file_id = details.get("output_file_id")
            if not output_file_id:
                return {
                    "batch_id": batch_id,
                    "retrieved": False,
                    "status": status,
                    "error": "Batch has no output file ID",
                }
            results = batch_bundle.download_batch_results(context, output_file_id)
            responses = self._extract_batch_responses(results)
            payload = {
                "batch_id": batch_id,
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "task_ids": task_ids or sorted(responses.keys()),
                "responses": responses,
            }
            result_path.parent.mkdir(parents=True, exist_ok=True)
            result_path.write_text(
                json.dumps(payload, indent=2),
                encoding="utf-8",
            )
            return {
                "batch_id": batch_id,
                "retrieved": True,
                "status": status,
                "path": str(result_path),
                "response_count": len(responses),
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "batch_id": batch_id,
                "retrieved": False,
                "error": str(exc),
            }

    async def _retrieve_batch_results(self, batch_id: str) -> Dict[str, Any]:
        try:
            from core.presets import batch_bundle

            context = batch_bundle.create_context(
                config=self.hub.config,
                batch_manager=self.hub.batch_manager,
            )
            details = batch_bundle.get_batch_details(context, batch_id)
            status = details.get("status")
            if status != "completed":
                return {
                    "batch_id": batch_id,
                    "retrieved": False,
                    "status": status,
                }
            output_file_id = details.get("output_file_id")
            if not output_file_id:
                return {
                    "batch_id": batch_id,
                    "retrieved": False,
                    "status": status,
                    "error": "Batch has no output file ID",
                }
            results = batch_bundle.download_batch_results(context, output_file_id)
            payload = batch_bundle.build_results_payload(details, results)
            result_path = self._batch_results_path(batch_id)
            result_path.parent.mkdir(parents=True, exist_ok=True)
            result_path.write_text(
                json.dumps(payload, indent=2),
                encoding="utf-8",
            )
            return {
                "batch_id": batch_id,
                "retrieved": True,
                "status": status,
                "path": str(result_path),
                "result_count": len(results),
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "batch_id": batch_id,
                "retrieved": False,
                "error": str(exc),
            }

    def _batch_results_path(self, batch_id: str) -> Path:
        return Path("artifacts/batch/results") / f"{batch_id}_results.json"

    def _batch_processed_path(self, batch_id: str) -> Path:
        return Path("artifacts/batch/results") / f"{batch_id}_processed.json"

    def _extract_batch_responses(self, results: List[Dict[str, Any]]) -> Dict[str, str]:
        responses: Dict[str, str] = {}
        for result in results:
            custom_id = result.get("custom_id") or result.get("id")
            if not custom_id:
                continue
            response_data = result.get("response", {})
            body = (
                response_data.get("body", {}) if isinstance(response_data, dict) else {}
            )
            choices = body.get("choices") if isinstance(body, dict) else None
            if not choices:
                continue
            message = choices[0].get("message", {})
            content = message.get("content")
            if content is not None:
                responses[str(custom_id)] = content
        return responses

    def _write_implementation_report(
        self, run_id: str, batch_id: str, report: str
    ) -> str:
        report_dir = Path("artifacts/batch/implementation_reports")
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / f"{batch_id}_pipeline_{run_id}.md"
        report_path.write_text(report, encoding="utf-8")
        return str(report_path)

    def _get_unified_batch(self) -> Optional[Any]:
        try:
            return getattr(self.hub, "unified_batch", None)
        except Exception:
            return None

    async def _submit_tasks_for_batch(
        self,
        tasks: List[Dict[str, Any]],
        *,
        description: str,
    ) -> List[str]:
        """Submit tasks via UnifiedBatch when available, with legacy fallback."""
        if not tasks:
            return []

        unified_batch = self._get_unified_batch()
        if unified_batch is not None:
            submission = await unified_batch.create_batch(
                tasks=tasks,
                description=description,
                intelligent=True,
            )
            return self._extract_batch_ids_from_submission(submission)

        batch_id = await self.hub.batch_manager.batch_multiple_tasks(tasks)
        return [batch_id] if batch_id else []

    def _extract_batch_ids_from_submission(self, submission: Any) -> List[str]:
        if not isinstance(submission, dict):
            return []

        batch_ids: List[str] = []
        direct = submission.get("batch_id")
        if isinstance(direct, str) and direct:
            batch_ids.append(direct)

        submitted_batches = submission.get("submitted_batches")
        if isinstance(submitted_batches, list):
            for item in submitted_batches:
                if not isinstance(item, dict):
                    continue
                candidate = item.get("batch_id")
                if isinstance(candidate, str) and candidate:
                    batch_ids.append(candidate)

        # dedupe while preserving order
        seen = set()
        unique: List[str] = []
        for batch_id in batch_ids:
            if batch_id in seen:
                continue
            seen.add(batch_id)
            unique.append(batch_id)
        return unique
