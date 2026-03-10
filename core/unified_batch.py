"""
Unified Batch System

Consolidates batch capabilities from:
- core/batch_manager.py
- core/optimization/batch_processor.py
- core/automation/batch_polling_service.py
- scripts/batch_auto_clear.py
- scripts/batch_recycler.py
- scripts/batch_workflow.py

Provides one API for submission, monitoring, parsing, and cleanup.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.batch_datamodel import ResultStatus
from core.batch_result_parser import BatchResultParser


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def stable_batch_id(prefix: str = "ub") -> str:
    return f"{prefix}-{int(time.time() * 1000)}"


@dataclass
class UnifiedBatchRequest:
    """A normalized batch request entry."""

    custom_id: str
    prompt: str
    model: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UnifiedBatchRun:
    """Unified batch run metadata for local tracking."""

    run_id: str
    provider_batch_id: str
    description: str
    task_count: int
    status: str
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    metadata: Dict[str, Any] = field(default_factory=dict)


class UnifiedBatch:
    """
    Unified batch orchestrator.

    Main capabilities:
    - create/submit batch
    - monitor batch state
    - retrieve and parse batch results
    - recycle parsed outputs into tasks
    - cleanup stale batch artifacts
    """

    def __init__(self, hub: Any, workspace_root: Optional[Path] = None):
        self.hub = hub
        self.workspace_root = workspace_root or Path.cwd()

        self.batch_root = self.workspace_root / "artifacts" / "batch"
        self.results_dir = self.batch_root / "results"
        self.runs_dir = self.batch_root / "runs"

        self.batch_root.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.runs_dir.mkdir(parents=True, exist_ok=True)

        self.parser = BatchResultParser()

        logger.info(f"📦 UnifiedBatch initialized (workspace: {self.workspace_root})")

    async def create_batch(
        self,
        tasks: List[Dict[str, Any]],
        description: str,
        metadata: Optional[Dict[str, Any]] = None,
        intelligent: bool = True,
        strategy: str = "adaptive",
        priority: str = "medium",
        deadline: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create and submit a batch via the hub batch manager."""
        if not tasks:
            raise ValueError("tasks cannot be empty")

        batch_manager = self._batch_manager()

        if intelligent:
            result = await batch_manager.submit_batch_intelligently(
                tasks=tasks,
                description=description,
                strategy=strategy,
                priority=priority,
                deadline=deadline,
                metadata=metadata or {},
            )
            # Intelligent mode may submit multiple provider batch IDs.
            provider_batch_ids = [
                item.get("batch_id")
                for item in result.get("submitted_batches", [])
                if item.get("batch_id")
            ]
            if provider_batch_ids:
                for provider_batch_id in provider_batch_ids:
                    self._persist_run(
                        UnifiedBatchRun(
                            run_id=stable_batch_id(),
                            provider_batch_id=provider_batch_id,
                            description=description,
                            task_count=len(tasks),
                            status="submitted",
                            metadata={
                                "intelligent": True,
                                "strategy": strategy,
                                "priority": priority,
                                **(metadata or {}),
                            },
                        )
                    )
            return result

        requests = batch_manager._convert_tasks_to_requests(tasks)  # noqa: SLF001
        provider_batch_id = await batch_manager.submit_batch(
            requests=requests,
            description=description,
            metadata=metadata or {},
        )

        run = UnifiedBatchRun(
            run_id=stable_batch_id(),
            provider_batch_id=provider_batch_id,
            description=description,
            task_count=len(tasks),
            status="submitted",
            metadata={"intelligent": False, **(metadata or {})},
        )
        self._persist_run(run)

        return {
            "run_id": run.run_id,
            "batch_id": provider_batch_id,
            "task_count": len(tasks),
            "status": "submitted",
        }

    async def execute_batch(
        self,
        tasks: List[Dict[str, Any]],
        description: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Alias for create_batch with default intelligent scheduling enabled."""
        return await self.create_batch(
            tasks=tasks,
            description=description,
            metadata=metadata,
            intelligent=True,
        )

    async def monitor_batch(self, provider_batch_id: str) -> Dict[str, Any]:
        """Get normalized status for a provider batch ID and update local run metadata."""
        batch_manager = self._batch_manager()

        status = await asyncio.to_thread(batch_manager.get_batch_status, provider_batch_id)
        normalized = self.normalize_status_payload(provider_batch_id, status)

        self._update_run_status(provider_batch_id, normalized["status"])
        return normalized

    async def monitor_batches(self, provider_batch_ids: List[str]) -> List[Dict[str, Any]]:
        """Monitor multiple provider batch IDs."""
        results: List[Dict[str, Any]] = []
        for batch_id in provider_batch_ids:
            try:
                results.append(await self.monitor_batch(batch_id))
            except Exception as exc:  # noqa: BLE001
                results.append(
                    {
                        "batch_id": batch_id,
                        "status": "error",
                        "error": str(exc),
                    }
                )
        return results

    async def retrieve_results(self, provider_batch_id: str) -> Dict[str, Any]:
        """
        Retrieve result lines from provider output file and persist to artifacts.

        Returns a dict containing:
        - batch_id
        - output_file_id
        - path
        - records_count
        """
        batch_manager = self._batch_manager()
        status = await asyncio.to_thread(batch_manager.get_batch_status, provider_batch_id)

        output_file_id = None
        raw = status.get("raw") if isinstance(status, dict) else None
        if raw and isinstance(raw, dict):
            output_file_id = raw.get("output_file_id")
        if not output_file_id:
            # batch_manager.get_batch_status currently does not expose output_file_id,
            # so attempt direct provider retrieval via client.
            try:
                batch_obj = await asyncio.to_thread(batch_manager.client.batches.retrieve, provider_batch_id)
                output_file_id = getattr(batch_obj, "output_file_id", None)
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"Unable to resolve output file for {provider_batch_id}: {exc}") from exc

        if not output_file_id:
            raise RuntimeError(f"No output_file_id available for batch {provider_batch_id}")

        content_obj = await asyncio.to_thread(batch_manager.client.files.content, str(output_file_id))
        text = getattr(content_obj, "text", "")
        records = self._parse_jsonl_records(text)

        output_path = self.results_dir / f"{provider_batch_id}_processed.json"
        with open(output_path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "batch_id": provider_batch_id,
                    "retrieved_at": utc_now_iso(),
                    "output_file_id": str(output_file_id),
                    "results": records,
                },
                handle,
                indent=2,
            )

        self._update_run_status(provider_batch_id, "results_retrieved")

        return {
            "batch_id": provider_batch_id,
            "output_file_id": str(output_file_id),
            "path": str(output_path),
            "records_count": len(records),
        }

    def parse_results(
        self,
        batch_id: str,
        *,
        from_file: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        Parse batch result JSON payload into standardized aggregated summary.
        """
        result_path = from_file or (self.results_dir / f"{batch_id}_processed.json")
        if not result_path.exists():
            raise FileNotFoundError(f"Result file not found: {result_path}")

        with open(result_path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)

        raw_results = payload.get("results", [])
        self.parser.create_batch_result(batch_id, total_items=len(raw_results), metadata={"source": str(result_path)})

        for row in raw_results:
            custom_id = str(row.get("custom_id", "unknown"))
            response = row.get("response", {}) or {}
            body = response.get("body", {}) if isinstance(response, dict) else {}
            error = row.get("error")

            status = ResultStatus.SUCCESS
            if error:
                status = ResultStatus.FAILED
            elif isinstance(response, dict) and response.get("status_code", 200) >= 400:
                status = ResultStatus.FAILED

            self.parser.add_result(
                batch_id=batch_id,
                item_id=custom_id,
                status=status,
                data=body if status == ResultStatus.SUCCESS else None,
                error=str(error) if error else None,
            )

        finalized = self.parser.finalize_batch(batch_id)
        summary = self.parser.get_batch_summary(batch_id)

        return {
            "batch_id": batch_id,
            "summary": summary,
            "status": finalized.status.value if finalized else "unknown",
        }

    def recycle_results(self, *, dry_run: bool = False, force: bool = False) -> Dict[str, Any]:
        """Recycle processed batch outputs back into actionable tasks."""
        from scripts.batch_recycler import BatchRecycler

        recycler = BatchRecycler()
        return recycler.recycle_all_pending(dry_run=dry_run, force=force)

    def auto_clear(self, *, dry_run: bool = False) -> Dict[str, Any]:
        """Run backlog auto-clear policy for completed/expired batches."""
        from scripts.batch_auto_clear import BatchAutoClear

        auto_clear = BatchAutoClear()
        return auto_clear.auto_clear_backlog(dry_run=dry_run)

    def run_workflow(self, *, dry_run: bool = False, force_recycle: bool = False) -> Dict[str, Any]:
        """Run clear + recycle workflow in one call."""
        clear_result = self.auto_clear(dry_run=dry_run)
        recycle_result = self.recycle_results(dry_run=dry_run, force=force_recycle)
        return {
            "cleared": clear_result,
            "recycled": recycle_result,
            "timestamp": utc_now_iso(),
        }

    def auto_cleanup(self, max_age_hours: int = 24) -> Dict[str, Any]:
        """
        Cleanup stale local batch artifacts and completed in-memory processor batches.
        """
        removed_files = 0
        cutoff = time.time() - (max_age_hours * 3600)

        for candidate in self.runs_dir.glob("*.json"):
            try:
                if candidate.stat().st_mtime < cutoff:
                    candidate.unlink(missing_ok=True)
                    removed_files += 1
            except Exception as exc:  # noqa: BLE001
                logger.debug(f"Failed to cleanup {candidate}: {exc}")

        processor_cleaned = 0
        try:
            from core.optimization.batch_processor import batch_processor

            processor_cleaned = batch_processor.cleanup_completed_batches(max_age_hours=max_age_hours)
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"Batch processor cleanup unavailable: {exc}")

        return {
            "removed_run_files": removed_files,
            "cleaned_processor_batches": processor_cleaned,
            "max_age_hours": max_age_hours,
        }

    def list_runs(self) -> List[Dict[str, Any]]:
        """List locally tracked unified batch runs."""
        runs: List[Dict[str, Any]] = []
        for path in sorted(self.runs_dir.glob("*.json")):
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    runs.append(json.load(handle))
            except Exception as exc:  # noqa: BLE001
                logger.debug(f"Failed to read run file {path}: {exc}")
        return runs

    def get_status(self) -> Dict[str, Any]:
        """Unified status snapshot."""
        runs = self.list_runs()
        status_counts: Dict[str, int] = {}
        for run in runs:
            state = str(run.get("status", "unknown"))
            status_counts[state] = status_counts.get(state, 0) + 1

        return {
            "type": "UnifiedBatch",
            "version": "1.0.0",
            "runs_total": len(runs),
            "status_counts": status_counts,
            "batch_root": str(self.batch_root),
        }

    def normalize_status_payload(self, batch_id: str, payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Return canonical batch status payload shape used across services/scripts."""
        raw = payload or {}
        status = str(raw.get("status", "unknown")).lower()
        request_counts = raw.get("request_counts", {}) or {}
        total = int(request_counts.get("total", 0) or 0)
        completed = int(request_counts.get("completed", 0) or 0)
        failed = int(request_counts.get("failed", 0) or 0)
        pending = max(total - completed - failed, 0)

        return {
            "batch_id": batch_id,
            "status": status,
            "state": status,
            "request_counts": {
                "total": total,
                "completed": completed,
                "failed": failed,
                "pending": pending,
            },
            "metadata": raw.get("metadata", {}) or {},
            "raw": raw,
        }

    def _batch_manager(self) -> Any:
        manager = getattr(self.hub, "batch_manager", None)
        if manager is None:
            raise RuntimeError("Batch manager is unavailable from hub")
        return manager

    def _persist_run(self, run: UnifiedBatchRun) -> None:
        path = self.runs_dir / f"{run.run_id}.json"
        payload = asdict(run)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)

    def _update_run_status(self, provider_batch_id: str, status: str) -> None:
        for path in self.runs_dir.glob("*.json"):
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                if payload.get("provider_batch_id") != provider_batch_id:
                    continue
                payload["status"] = status
                payload["updated_at"] = utc_now_iso()
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle, indent=2)
            except Exception as exc:  # noqa: BLE001
                logger.debug(f"Failed updating run file {path}: {exc}")

    def _parse_jsonl_records(self, raw: str) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                records.append({"raw": line, "error": "invalid_jsonl_line"})
        return records
