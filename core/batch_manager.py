"""
Batch Manager - Unified OpenAI Batch API operations.

DEPRECATED: This asset is no longer being used for active OpenAI batching.
It remains as a 'lessonable' asset for historical reference.
"""

import json
import os
import uuid
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, List
from loguru import logger

try:
    import openai
except Exception as exc:  # noqa: BLE001
    openai = None
    _OPENAI_IMPORT_ERROR = exc
else:
    _OPENAI_IMPORT_ERROR = None
from core.protocol_manager import ManagerProtocol
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)


class BatchManager(ManagerProtocol, LifecycleStateMixin):  # type: ignore[misc]
    """Unified manager for OpenAI Batch API operations."""

    def __init__(self, config, ws_manager=None):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.config = config
        self.base_url = None
        batch_api_key = os.getenv("OPENAI_BATCH_API_KEY", "").strip()
        api_key = batch_api_key or config.openai_api_key.get_secret_value()
        if api_key:
            api_key = api_key.strip()
        if batch_api_key:
            batch_base_url = os.getenv("OPENAI_BATCH_BASE_URL", "").strip()
            if batch_base_url:
                self.base_url = batch_base_url
            else:
                self.base_url = "https://api.openai.com/v1"
        if openai is None:
            self.client = None
            logger.warning(
                f"OpenAI client unavailable; batch operations disabled: {_OPENAI_IMPORT_ERROR}"
            )
        elif not api_key or api_key == "placeholder":
            self.client = None
            logger.warning("OpenAI API key missing; batch operations disabled.")
        else:
            if self.base_url:
                self.client = openai.OpenAI(api_key=api_key, base_url=self.base_url)
            else:
                self.client = openai.OpenAI(api_key=api_key)
        self.batch_dir = Path("artifacts/batch")
        self.batch_dir.mkdir(parents=True, exist_ok=True)
        self.ws_manager = ws_manager
        self._transition_state(LifecycleState.RUNNING)
        logger.info("BatchManager initialized")

    def _ensure_client(self) -> None:
        if self.client is None:
            if _OPENAI_IMPORT_ERROR:
                raise RuntimeError(f"OpenAI client unavailable: {_OPENAI_IMPORT_ERROR}")
            raise RuntimeError("OpenAI client unavailable (missing API key).")

    def _coerce_metadata(self, metadata: Dict[str, Any]) -> Dict[str, str]:
        coerced: Dict[str, str] = {}
        for key, value in metadata.items():
            if value is None:
                continue
            coerced[str(key)] = str(value)
        return coerced

    def _resolve_batch_model(self) -> str:
        batch_model = os.getenv("OPENAI_BATCH_MODEL", "").strip()
        if batch_model:
            return batch_model
        config_model = getattr(self.config, "openai_model", "")
        if config_model:
            config_model = str(config_model).strip()
        fallback = os.getenv("OPENAI_BATCH_FALLBACK_MODEL", "gpt-4o-mini").strip()
        if not config_model:
            return fallback
        if "/" in config_model:
            logger.warning(
                "Configured model not supported for batch; using fallback model."
            )
            return fallback
        return config_model

    def _format_task_prompt(self, task: Dict[str, Any]) -> str:
        task_id = task.get("id") or task.get("task_id") or "unknown"
        title = task.get("title") or "Untitled Task"
        priority = task.get("priority", "medium")
        status = task.get("status", "unknown")
        quest_id = task.get("quest_id", "")
        description = task.get("description") or ""
        dependencies = task.get("dependencies") or task.get("depends_on") or []
        tags = task.get("tags") or []
        artifacts_path = task.get("artifacts_path") or ""

        deps_display = (
            dependencies if isinstance(dependencies, list) else [dependencies]
        )
        deps_text = ", ".join([str(dep) for dep in deps_display if dep]) or "none"
        tags_text = ", ".join([str(tag) for tag in tags if tag]) or "none"
        quest_text = quest_id or "none"
        artifacts_text = artifacts_path or "none"
        description_text = description.strip() or "No description provided."

        return (
            f"Task ID: {task_id}\n"
            f"Title: {title}\n"
            f"Priority: {priority}\n"
            f"Status: {status}\n"
            f"Quest ID: {quest_text}\n"
            f"Dependencies: {deps_text}\n"
            f"Tags: {tags_text}\n"
            f"Artifacts Path: {artifacts_text}\n\n"
            f"Description:\n{description_text}\n\n"
            "Provide a detailed, AAS-specific implementation plan. If code changes are "
            "required, include fenced code blocks with explicit file paths using this format:\n"
            "File: path/to/file.py\n"
            "```python\n"
            "# code\n"
            "```\n"
            "Also include validation or test steps."
        )

    async def submit_batch_intelligently(
        self,
        tasks: List[Dict[str, Any]],
        description: str,
        strategy: str = "adaptive",
        priority: str = "medium",
        deadline: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Submit a batch with intelligent optimization for size, timing, and resource allocation.

        This method uses the Predictive Batch Optimizer to determine optimal configuration.
        """
        try:
            # Get batch optimizer from hub if available
            batch_optimizer = None
            if (
                hasattr(self, "hub")
                and self.hub
                and hasattr(self.hub, "batch_optimizer")
            ):
                batch_optimizer = self.hub.batch_optimizer
            elif hasattr(self, "_batch_optimizer"):
                batch_optimizer = self._batch_optimizer

            if not batch_optimizer:
                # Fallback to regular batch submission
                logger.info(
                    "🔄 Batch optimizer not available, using standard submission"
                )
                requests = self._convert_tasks_to_requests(tasks)
                batch_id = await self.submit_batch(
                    requests, description, metadata or {}
                )
                return {
                    "batch_id": batch_id,
                    "optimization_used": False,
                    "message": "Standard batch submission used",
                }

            # Parse deadline if provided
            deadline_dt = None
            if deadline:
                from datetime import datetime

                try:
                    deadline_dt = datetime.fromisoformat(deadline)
                except ValueError:
                    logger.warning(f"Invalid deadline format: {deadline}")

            # Get optimization prediction
            from core.batch_datamodel import BatchStrategy

            strategy_enum = (
                BatchStrategy(strategy.lower())
                if strategy.lower() in [s.value for s in BatchStrategy]
                else BatchStrategy.ADAPTIVE
            )

            prediction = batch_optimizer.predict_optimal_batch_configuration(
                tasks=tasks,
                strategy=strategy_enum,
                priority=priority,
                deadline=deadline_dt,
            )

            # Split tasks into optimal batches
            batch_groups = self._split_tasks_into_optimal_batches(
                tasks, prediction.optimal_batch_size
            )

            submitted_batches = []

            for i, task_group in enumerate(batch_groups):
                # Convert tasks to requests
                requests = self._convert_tasks_to_requests(task_group)

                # Enhanced metadata with prediction info
                enhanced_metadata = {
                    **(metadata or {}),
                    "optimization_used": True,
                    "predicted_batch_size": prediction.optimal_batch_size,
                    "predicted_processing_time_seconds": prediction.estimated_processing_time.total_seconds(),
                    "predicted_cost": prediction.estimated_cost,
                    "strategy_used": prediction.strategy_used.value,
                    "confidence": prediction.confidence,
                    "batch_group": i + 1,
                    "total_groups": len(batch_groups),
                }

                # Submit batch
                batch_description = f"{description} (Group {i+1}/{len(batch_groups)})"
                batch_id = await self.submit_batch(
                    requests, batch_description, enhanced_metadata
                )

                submitted_batches.append(
                    {
                        "batch_id": batch_id,
                        "task_count": len(task_group),
                        "group_number": i + 1,
                    }
                )

            # Return comprehensive result
            result = {
                "submitted_batches": submitted_batches,
                "optimization_used": True,
                "prediction": {
                    "optimal_batch_size": prediction.optimal_batch_size,
                    "estimated_processing_time_seconds": prediction.estimated_processing_time.total_seconds(),
                    "estimated_cost": prediction.estimated_cost,
                    "confidence": prediction.confidence,
                    "strategy_used": prediction.strategy_used.value,
                    "reasoning": prediction.reasoning,
                    "recommended_timing": prediction.recommended_timing.isoformat(),
                },
                "total_tasks": len(tasks),
                "total_batches": len(batch_groups),
            }

            logger.success(
                f"🎯 Intelligently submitted {len(batch_groups)} optimized batches for {len(tasks)} tasks"
            )
            return result

        except Exception as e:
            logger.error(f"Intelligent batch submission failed: {e}")
            # Fallback to regular submission
            requests = self._convert_tasks_to_requests(tasks)
            batch_id = await self.submit_batch(requests, description, metadata or {})
            return {
                "batch_id": batch_id,
                "optimization_used": False,
                "error": str(e),
                "message": "Fell back to standard batch submission",
            }

    def _convert_tasks_to_requests(
        self, tasks: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Convert task objects to OpenAI batch request format."""
        requests = []

        model = self._resolve_batch_model()
        for task in tasks:
            prompt = self._format_task_prompt(task)
            task_id = task.get("id", f"task-{len(requests)}")

            request = {
                "custom_id": task_id,
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert software architect and implementation specialist. Provide detailed, actionable implementation plans.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 4000,
                    "temperature": 0.7,
                },
            }

            requests.append(request)

        return requests

    def _split_tasks_into_optimal_batches(
        self, tasks: List[Dict[str, Any]], optimal_batch_size: int
    ) -> List[List[Dict[str, Any]]]:
        """Split tasks into optimally-sized batches."""
        batches = []

        for i in range(0, len(tasks), optimal_batch_size):
            batch = tasks[i : i + optimal_batch_size]
            batches.append(batch)

        return batches

    def learn_from_batch_completion(
        self,
        batch_id: str,
        processing_time_seconds: float,
        cost: float,
        success_rate: float,
        request_count: int,
    ):
        """
        Learn from batch completion to improve future predictions.

        This method should be called when a batch completes to enable learning.
        """
        try:
            # Get batch optimizer
            batch_optimizer = None
            if (
                hasattr(self, "hub")
                and self.hub
                and hasattr(self.hub, "batch_optimizer")
            ):
                batch_optimizer = self.hub.batch_optimizer

            if not batch_optimizer:
                logger.debug("Batch optimizer not available for learning")
                return

            # Get batch status to find original prediction
            batch_status = self.get_batch_status(batch_id)
            metadata = batch_status.get("metadata", {})

            if not metadata.get("optimization_used"):
                logger.debug(f"Batch {batch_id} was not optimized, skipping learning")
                return

            # Create prediction object from metadata
            from core.batch_datamodel import BatchPrediction, BatchStrategy
            from datetime import timedelta, datetime

            prediction = BatchPrediction(
                optimal_batch_size=metadata.get("predicted_batch_size", request_count),
                estimated_processing_time=timedelta(
                    seconds=metadata.get("predicted_processing_time_seconds", 0)
                ),
                estimated_cost=metadata.get("predicted_cost", 0.0),
                confidence=metadata.get("confidence", 0.5),
                strategy_used=BatchStrategy(metadata.get("strategy_used", "balanced")),
                reasoning=[],
                recommended_timing=datetime.now(),
                resource_requirements={},
            )

            # Create actual outcome
            actual_outcome = {
                "processing_time_seconds": processing_time_seconds,
                "cost": cost,
                "success_rate": success_rate,
                "request_count": request_count,
            }

            # Learn from outcome
            batch_optimizer.learn_from_batch_outcome(
                batch_id, prediction, actual_outcome
            )

            logger.success(f"📊 Learned from batch completion: {batch_id}")

        except Exception as e:
            logger.error(f"Failed to learn from batch completion: {e}")

    async def submit_batch(
        self,
        requests: List[Dict[str, Any]],
        description: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Submit a batch job with automatic request formatting."""
        self._ensure_client()
        safe_metadata = self._coerce_metadata(metadata or {})
        try:
            batch_id = await asyncio.to_thread(
                self._submit_batch_sync, requests, description, safe_metadata
            )
        except Exception as e:
            logger.error(f"Failed to submit batch: {e}")
            raise

        if self.ws_manager:
            from datetime import datetime

            await self.ws_manager.broadcast(
                {
                    "event_type": "BATCH_SUBMITTED",
                    "batch_id": batch_id,
                    "description": description,
                    "task_count": len(requests),
                    "timestamp": datetime.now().isoformat(),
                }
            )

        return batch_id

    def _submit_batch_sync(
        self,
        requests: List[Dict[str, Any]],
        description: str,
        metadata: Dict[str, Any],
    ) -> str:
        """Sync portion of batch submission to keep the event loop responsive."""
        self._ensure_client()
        # 1. Create JSONL locally
        batch_uuid = uuid.uuid4().hex[:32]
        input_file = self.batch_dir / f"batch_{batch_uuid}_input.jsonl"
        with open(input_file, "w", encoding="utf-8") as f:
            for req in requests:
                f.write(json.dumps(req) + "\n")

        # 2. Upload to OpenAI
        with open(input_file, "rb") as f:
            file_obj = self.client.files.create(file=f, purpose="batch")

        # 3. Submit batch
        batch = self.client.batches.create(
            input_file_id=file_obj.id,
            endpoint="/v1/chat/completions",
            completion_window="24h",
            metadata=metadata,
        )

        logger.success(f"Submitted batch {batch.id}: {description}")
        return batch.id

    def get_batch_status(self, batch_id: str) -> Dict[str, Any]:
        """Get batch status and progress."""
        self._ensure_client()
        try:
            batch = self.client.batches.retrieve(batch_id)
            return {
                "id": batch.id,
                "status": batch.status,
                "created_at": batch.created_at,
                "request_counts": {
                    "total": batch.request_counts.total,
                    "completed": batch.request_counts.completed,
                    "failed": batch.request_counts.failed,
                },
                "metadata": batch.metadata,
            }
        except Exception as e:
            logger.error(f"Failed to get batch status for {batch_id}: {e}")
            raise

    # ===== Legacy compatibility wrappers (deprecated) =====

    def supports_batch_api(self) -> bool:
        """Deprecated: use hub.unified_batch capabilities instead."""
        logger.warning("BatchManager.supports_batch_api() is deprecated; use hub.unified_batch")
        return self.client is not None

    def get_status_by_id(self, batch_id: str) -> Dict[str, Any]:
        """Deprecated alias for get_batch_status (kept for legacy callers)."""
        logger.warning("BatchManager.get_status_by_id() is deprecated; use hub.unified_batch.monitor_batch")
        return self.get_batch_status(batch_id)

    async def get_results(self, batch_id: str) -> List[Dict[str, Any]]:
        """Deprecated result retrieval helper kept for legacy script paths."""
        logger.warning("BatchManager.get_results() is deprecated; use hub.unified_batch.retrieve_results/parse_results")
        self._ensure_client()
        try:
            batch = await asyncio.to_thread(self.client.batches.retrieve, batch_id)
            output_file_id = getattr(batch, "output_file_id", None)
            if not output_file_id:
                return []
            content = await asyncio.to_thread(self.client.files.content, str(output_file_id))
            text = getattr(content, "text", "")
            rows: List[Dict[str, Any]] = []
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    rows.append({"raw": line, "error": "invalid_jsonl_line"})
            return rows
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Failed to retrieve results for {batch_id}: {exc}")
            return []

    def list_active_batches(self) -> List[Dict[str, Any]]:
        """List all active/pending batches."""
        try:
            if self.client is None:
                return []
            batches = self.client.batches.list(limit=100)
            return [
                {"id": b.id, "status": b.status, "metadata": b.metadata}
                for b in batches.data
                if b.status in ["validating", "in_progress", "finalizing"]
            ]
        except Exception as e:
            logger.error(f"Failed to list batches: {e}")
            return []

    # ===== Protocol Implementation =====

    def get_status(self, batch_id: Optional[str] = None) -> dict:
        """Return manager status or batch status (legacy `batch_id` compatibility)."""
        if batch_id is not None:
            logger.warning("BatchManager.get_status(batch_id) is deprecated; use get_batch_status(batch_id)")
            return self.get_batch_status(batch_id)

        active = self.list_active_batches()
        client_available = self.client is not None
        
        payload = (
            StatusPayloadBuilder("BatchManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(
                HealthStatus.HEALTHY if client_available and self.batch_dir.exists()
                else HealthStatus.DEGRADED if self.batch_dir.exists()
                else HealthStatus.UNHEALTHY
            )
            .with_metric("active_batches", len(active))
            .with_metric("client_available", client_available)
            .with_metric("batch_dir_exists", self.batch_dir.exists())
            .with_config("batch_dir", str(self.batch_dir))
            .with_config("base_url", str(self.base_url) if self.base_url else "default")
            .build()
        )
        
        # Preserve legacy top-level keys for backward compatibility
        payload.update({
            "type": "BatchManager",
            "version": "2.1",
            "active_batches": len(active),
            "batch_dir": str(self.batch_dir),
        })
        return payload

    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for BatchManager."""
        client_ok = self.client is not None
        dir_ok = self.batch_dir.exists()
        is_healthy = client_ok and dir_ok
        
        return (
            HealthCheckResult(
                status=HealthStatus.HEALTHY if is_healthy else HealthStatus.DEGRADED,
                is_healthy=is_healthy,
                message="BatchManager operational" if is_healthy else "BatchManager degraded"
            )
            .add_check("openai_client", client_ok)
            .add_check("batch_directory", dir_ok)
        )

    def validate(self) -> bool:
        """Validate BatchManager state."""
        return self.batch_dir.exists()

    async def batch_task(
        self, task_id: str, task_details: Dict[str, Any]
    ) -> Optional[str]:
        """
        High-level method to batch a single task.
        """
        model = self._resolve_batch_model()
        prompt = self._format_task_prompt({**task_details, "id": task_id})
        request = {
            "custom_id": task_id,
            "method": "POST",
            "url": "/v1/chat/completions",
            "body": {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert software architect.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 4000,
                "temperature": 0.7,
            },
        }

        return await self.submit_batch(
            requests=[request],
            description=f"Implementation plan for {task_id}",
            metadata={"task_id": task_id},
        )

    async def batch_multiple_tasks(self, tasks: List[Dict[str, Any]]) -> Optional[str]:
        """
        High-level method to batch multiple tasks.
        """
        requests = []
        model = self._resolve_batch_model()
        for task in tasks:
            prompt = self._format_task_prompt(task)
            requests.append(
                {
                    "custom_id": task["id"],
                    "method": "POST",
                    "url": "/v1/chat/completions",
                    "body": {
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 2000,
                    },
                }
            )

        return await self.submit_batch(
            requests=requests,
            description=f"Multi-task batch: {len(tasks)} tasks",
            metadata={"task_count": len(tasks)},
        )
