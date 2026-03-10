from __future__ import annotations

import asyncio
import os
import time
from typing import Any, Dict, List, Optional

from loguru import logger

from core.automation.integration_engine import PipelineStatus, StageResult, PipelineRun

FAILED_BATCH_STATES = {"failed", "expired", "canceled", "cancelled"}


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


class BatchPollingService:
    """Background service to refresh batch-backed pipeline runs."""

    def __init__(
        self,
        hub: Any,
        *,
        poll_interval_s: Optional[float] = None,
        max_runs: Optional[int] = None,
    ) -> None:
        self.hub = hub
        self.poll_interval_s = poll_interval_s or float(
            os.getenv("AAS_BATCH_POLL_INTERVAL", "60")
        )
        if max_runs is None:
            self.max_runs = int(os.getenv("AAS_BATCH_POLL_MAX_RUNS", "50"))
        else:
            self.max_runs = max_runs
        self._stop_event = asyncio.Event()
        self._task: Optional[asyncio.Task] = None

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self.run())

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def run(self) -> None:
        while not self._stop_event.is_set():
            interval = self._resolve_interval()
            if not self._enabled():
                await asyncio.sleep(interval)
                continue
            try:
                await self._poll_once()
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"Batch poller failed: {exc}")
            await asyncio.sleep(interval)

    def _enabled(self) -> bool:
        env = os.getenv("AAS_BATCH_POLL_ENABLED")
        if env is None:
            return bool(getattr(self.hub.config, "batch_auto_monitor", False))
        return _truthy(env)

    def _resolve_interval(self) -> float:
        env = os.getenv("AAS_BATCH_POLL_INTERVAL")
        if not env:
            return self.poll_interval_s
        try:
            value = float(env)
        except ValueError:
            return self.poll_interval_s
        return max(5.0, value)

    async def _poll_once(self) -> None:
        engine = getattr(self.hub, "integration_engine", None)
        if not engine:
            return
        unified_batch = getattr(self.hub, "unified_batch", None)
        if not unified_batch:
            return

        runs = engine.list_pipeline_runs()
        if self.max_runs and self.max_runs > 0:
            runs = runs[-self.max_runs :]

        for entry in runs:
            run_id = entry.get("run_id")
            if not run_id:
                continue
            run = engine.load_pipeline_run(run_id)
            if not run:
                continue
            if not self._should_watch_run(run):
                continue
            await self._refresh_run(engine, run)

    def _should_watch_run(self, run: PipelineRun) -> bool:
        if not run.batch_ids:
            return False
        if run.status in {
            PipelineStatus.FAILED,
            PipelineStatus.COMPLETED,
            PipelineStatus.PAUSED,
        }:
            return False
        metadata = run.metadata or {}
        needs_wait = bool(metadata.get("wait_for_batch")) or bool(
            metadata.get("implement")
        )
        needs_implement = bool(metadata.get("implement"))
        wait_stage = self._stage_by_name(run, "wait")
        implement_stage = self._stage_by_name(run, "implement")
        if needs_wait and (
            wait_stage is None or wait_stage.status in {"partial", "failed", "skipped"}
        ):
            return True
        if needs_implement and (
            implement_stage is None
            or implement_stage.status in {"partial", "failed", "skipped"}
        ):
            return True
        return run.status in {
            PipelineStatus.BATCHING,
            PipelineStatus.WAITING,
            PipelineStatus.IMPLEMENTING,
        }

    async def _refresh_run(self, engine: Any, run: PipelineRun) -> None:
        metadata = run.metadata or {}
        needs_wait = bool(metadata.get("wait_for_batch")) or bool(
            metadata.get("implement")
        )
        needs_implement = bool(metadata.get("implement"))

        statuses = await self._fetch_batch_statuses(run.batch_ids)
        failed = [item for item in statuses if item.get("state") in FAILED_BATCH_STATES]
        pending = [item for item in statuses if item.get("state") not in {"completed"}]

        if failed:
            wait_result = StageResult(
                stage="wait",
                status="failed",
                output={"batches": statuses},
                errors=[
                    f"{item['batch_id']} -> {item.get('state')}" for item in failed
                ],
            )
            if needs_wait:
                self._upsert_stage_result(run, wait_result)
            run.status = PipelineStatus.FAILED
            run.current_stage = "failed"
            run.completed_at = time.time()
            engine._append_run_errors(run, wait_result.errors)
            engine._update_progress(run, len(run.stage_results), self._total_steps(run))
            engine._persist_pipeline_run(run)
            return

        if pending:
            wait_result = StageResult(
                stage="wait",
                status="partial",
                output={"batches": statuses},
                warnings=["One or more batches still in progress."],
            )
            if needs_wait:
                self._upsert_stage_result(run, wait_result)
            run.status = PipelineStatus.WAITING
            run.current_stage = "wait"
            run.completed_at = None
            engine._update_progress(run, len(run.stage_results), self._total_steps(run))
            engine._persist_pipeline_run(run)
            return

        retrievals = []
        missing_results = []
        for batch_id in run.batch_ids:
            retrieval = await engine._ensure_processed_results(
                batch_id, task_ids=run.task_ids
            )
            retrievals.append(retrieval)
            if not retrieval.get("path"):
                missing_results.append(batch_id)

        wait_status = "success" if not missing_results else "partial"
        wait_warnings = []
        if missing_results:
            wait_warnings.append(
                "Processed batch results missing for one or more batches."
            )
        wait_result = StageResult(
            stage="wait",
            status=wait_status,
            output={"batches": statuses, "retrievals": retrievals},
            warnings=wait_warnings,
        )
        if needs_wait:
            self._upsert_stage_result(run, wait_result)

        implement_result = None
        if needs_implement and not missing_results:
            implement_result = await engine._run_implement_stage(run)
            self._upsert_stage_result(run, implement_result)

        if missing_results:
            run.status = PipelineStatus.WAITING
            run.current_stage = "wait"
            run.completed_at = None
        elif implement_result and implement_result.status == "failed":
            run.status = PipelineStatus.FAILED
            run.current_stage = "failed"
            run.completed_at = time.time()
            engine._append_run_errors(run, implement_result.errors)
        elif needs_implement and implement_result:
            if implement_result.status == "success":
                run.status = PipelineStatus.COMPLETED
                run.current_stage = "completed"
                run.completed_at = time.time()
            else:
                run.status = PipelineStatus.IMPLEMENTING
                run.current_stage = "implement"
                run.completed_at = None
        else:
            run.status = PipelineStatus.COMPLETED
            run.current_stage = "completed"
            run.completed_at = time.time()

        engine._update_progress(run, len(run.stage_results), self._total_steps(run))
        engine._persist_pipeline_run(run)

    async def _fetch_batch_statuses(self, batch_ids: List[str]) -> List[Dict[str, Any]]:
        statuses: List[Dict[str, Any]] = []
        unified_batch = getattr(self.hub, "unified_batch", None)
        for batch_id in batch_ids:
            try:
                if unified_batch is not None:
                    status = await unified_batch.monitor_batch(batch_id)
                    state = str(status.get("state", status.get("status", "unknown"))).lower()
                else:
                    status = await asyncio.to_thread(
                        self.hub.batch_manager.get_batch_status, batch_id
                    )
                    state = str(status.get("status", "unknown")).lower()
                statuses.append(
                    {"batch_id": batch_id, "status": status, "state": state}
                )
            except Exception as exc:  # noqa: BLE001
                statuses.append(
                    {
                        "batch_id": batch_id,
                        "status": {"status": "error"},
                        "state": "error",
                        "error": str(exc),
                    }
                )
        return statuses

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

    def _total_steps(self, run: PipelineRun) -> int:
        metadata = run.metadata or {}
        return (
            2
            + (1 if metadata.get("wait_for_batch") else 0)
            + (1 if metadata.get("implement") else 0)
            + (1 if metadata.get("validate") else 0)
            + (1 if metadata.get("deploy") else 0)
            + (1 if metadata.get("notify") else 0)
        )
