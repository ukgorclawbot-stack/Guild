"""
Coordination preset bundle.

Shared helpers for agent collaboration: check-ins, locks, and help requests.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from core.collaboration_manager import AgentCollaborationManager
from core.config import AASConfig, load_config
from core.db_manager import DatabaseManager, get_db_manager


@dataclass
class CoordinationContext:
    manager: AgentCollaborationManager


def create_context(
    *,
    config: Optional[AASConfig] = None,
    db: Optional[DatabaseManager] = None,
) -> CoordinationContext:
    resolved_config = config or load_config(use_db=False)
    resolved_db = db or get_db_manager()
    manager = AgentCollaborationManager(db=resolved_db, config=resolved_config)
    return CoordinationContext(manager=manager)


def check_in(
    context: CoordinationContext,
    agent_name: str,
    *,
    capabilities: Optional[Dict[str, Any]] = None,
    agent_version: Optional[str] = None,
) -> str:
    return context.manager.check_in(
        agent_name=agent_name,
        capabilities=capabilities,
        agent_version=agent_version,
    )


def check_out(context: CoordinationContext, session_id: str) -> None:
    context.manager.check_out(session_id)


def heartbeat(context: CoordinationContext, session_id: str) -> None:
    context.manager.heartbeat(session_id)


def list_active_agents(context: CoordinationContext) -> List[Dict[str, Any]]:
    return context.manager.get_active_agents()


def acquire_lock(
    context: CoordinationContext,
    task_id: str,
    session_id: str,
    *,
    lock_type: str = "active",
    timeout_minutes: int = 60,
) -> bool:
    return context.manager.acquire_task_lock(
        task_id=task_id,
        session_id=session_id,
        lock_type=lock_type,
        timeout_minutes=timeout_minutes,
    )


def release_lock(context: CoordinationContext, task_id: str, session_id: str) -> None:
    context.manager.release_task_lock(task_id, session_id)


def request_help(
    context: CoordinationContext,
    task_id: str,
    requester_session_id: str,
    help_type: str,
    help_context: str,
    *,
    urgency: str = "medium",
    estimated_time: Optional[int] = None,
) -> str:
    return context.manager.request_help(
        task_id=task_id,
        requester_session_id=requester_session_id,
        help_type=help_type,
        context=help_context,
        urgency=urgency,
        estimated_time=estimated_time,
    )


def accept_help(
    context: CoordinationContext,
    request_id: str,
    helper_session_id: str,
    response_message: Optional[str] = None,
) -> bool:
    return context.manager.accept_help_request(
        request_id=request_id,
        helper_session_id=helper_session_id,
        response_message=response_message,
    )


def complete_help(
    context: CoordinationContext,
    request_id: str,
    outcome: str,
) -> bool:
    context.manager.complete_help_request(request_id, outcome)
    return True


def list_open_help_requests(context: CoordinationContext) -> List[Dict[str, Any]]:
    return context.manager.get_open_help_requests()


def find_best_agent(
    context: CoordinationContext,
    task_description: str,
    *,
    task_tags: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    return context.manager.find_best_agent_for_task(
        task_description,
        task_tags=task_tags,
    )
