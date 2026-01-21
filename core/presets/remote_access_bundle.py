"""
Remote access preset bundle.

Shared helpers for remote access audits and plans.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.remote_access_manager import RemoteAccessManager


@dataclass
class RemoteAccessContext:
    manager: RemoteAccessManager


def create_context(workspace_root: Path | str = ".") -> RemoteAccessContext:
    return RemoteAccessContext(manager=RemoteAccessManager(workspace_root))


def audit(
    context: RemoteAccessContext,
    *,
    domain: Optional[str] = None,
    include_github: bool = False,
    github_query: Optional[str] = None,
    save: bool = True,
) -> Dict[str, Any]:
    return context.manager.audit(
        domain=domain,
        include_github=include_github,
        github_query=github_query,
        save=save,
    )


def build_task_plan(
    context: RemoteAccessContext, report: Dict[str, Any]
) -> List[Dict[str, str]]:
    return context.manager.build_task_plan(report)
