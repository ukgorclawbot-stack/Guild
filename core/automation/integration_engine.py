from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger

from core.db_models import Task, TaskStatus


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


class IntegrationEngine:
    """
    Glue layer for the automation pipeline.

    Starts with goal decomposition and optional batch submission, leaving
    implementation and validation stages to downstream components.
    """

    def __init__(self, hub: Any) -> None:
        self.hub = hub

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
                batch_id = await self.hub.batch_manager.batch_multiple_tasks(tasks)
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
                    from scripts.batch_auto_clear import BatchAutoClear

                    clear_result = await asyncio.to_thread(
                        BatchAutoClear().auto_clear_backlog, dry_run
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"IntegrationEngine batch auto-clear failed: {exc}")
                    errors.append(str(exc))

        try:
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
                batch_id = await self.hub.batch_manager.batch_multiple_tasks(tasks)
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"IntegrationEngine quest batch failed: {exc}")
                errors.append(str(exc))

        return QuestBatchRun(
            quest_id=quest_id, task_ids=task_ids, batch_id=batch_id, errors=errors
        )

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
            tasks.append({"id": row.id, "title": row.title, "priority": priority})
        return tasks

    def _has_openai_key(self) -> bool:
        try:
            key = self.hub.config.openai_api_key.get_secret_value()
        except Exception:
            return False
        return bool(key and key != "placeholder")
