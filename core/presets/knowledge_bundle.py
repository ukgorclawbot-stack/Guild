"""
Knowledge preset bundle.

Shared helpers for the knowledge graph manager.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from core.config import AASConfig, load_config
from core.db_manager import DatabaseManager, get_db_manager
from core.knowledge_manager import KnowledgeManager


@dataclass
class KnowledgeContext:
    manager: KnowledgeManager


def create_context(
    *,
    config: Optional[AASConfig] = None,
    db: Optional[DatabaseManager] = None,
) -> KnowledgeContext:
    resolved_config = config or load_config(use_db=False)
    resolved_db = db or get_db_manager()
    manager = KnowledgeManager(config=resolved_config, db=resolved_db)
    return KnowledgeContext(manager=manager)


def add_error_pattern(
    context: KnowledgeContext,
    error_message: str,
    *,
    solution: Optional[str] = None,
    task_id: Optional[str] = None,
) -> Any:
    return context.manager.add_error_pattern(
        error_message=error_message,
        solution=solution,
        task_id=task_id,
    )


def find_solutions(
    context: KnowledgeContext, query: str, limit: int = 5
) -> List[Dict[str, Any]]:
    return context.manager.find_solutions(query, limit=limit)


def index_task_result(
    context: KnowledgeContext, task_id: str, success: bool, output: str
) -> None:
    context.manager.index_task_result(task_id, success, output)


def add_thought(
    context: KnowledgeContext,
    agent_id: str,
    task_id: str,
    thought: str,
    *,
    thought_context: Optional[Dict[str, Any]] = None,
) -> Any:
    return context.manager.add_thought(
        agent_id=agent_id,
        task_id=task_id,
        thought=thought,
        context=thought_context,
    )


def get_shared_memory(
    context: KnowledgeContext, task_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    return context.manager.get_shared_memory(task_id)


def correlate_knowledge(
    context: KnowledgeContext,
    source_id: Any,
    target_id: Any,
    *,
    relationship: str = "related",
) -> Any:
    return context.manager.correlate_knowledge(source_id, target_id, relationship)


def find_similar_quests(context: KnowledgeContext, goal: str) -> List[Dict[str, Any]]:
    return context.manager.find_similar_quests(goal)
