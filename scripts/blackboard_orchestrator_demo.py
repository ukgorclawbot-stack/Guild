#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.blackboard_orchestrator import (
    AgentOutcome,
    BlackboardOrchestrator,
    Layer,
    SQLiteGovernanceMemory,
    SQLiteSessionStore,
    TaskSpec,
    TaskStatus,
)


async def demo_processing_agent(_state, task):
    retry_count = int(task.payload.get("_demo_retry") or 0)
    if retry_count == 0 and not task.payload.get("guidance"):
        task.payload["_demo_retry"] = 1
        return AgentOutcome(
            status=TaskStatus.SELF_HEALING_REQUIRED,
            output={"ok": False},
            validation_score=0.0,
            errors=["HTTP 500 transient backend error"],
            feedback="backend returned 500",
        )
    return AgentOutcome(
        status=TaskStatus.COMPLETED,
        output={
            "ok": True,
            "message": "processing recovered using investigation guidance",
            "guidance": task.payload.get("guidance") or [],
        },
        validation_score=0.93,
    )


def main() -> int:
    artifacts_dir = project_root / "artifacts" / "blackboard"
    governance_db = artifacts_dir / "governance_memory.db"
    sessions_db = artifacts_dir / "sessions.db"

    orchestrator = BlackboardOrchestrator(
        processing_agent=demo_processing_agent,
        governance_memory=SQLiteGovernanceMemory(governance_db),
        session_store=SQLiteSessionStore(sessions_db),
        max_steps=40,
    )

    state = orchestrator.run(
        objective="Demonstrate blackboard orchestration with reflector and self-healing",
        session_id="demo-blackboard-001",
        tasks=[
            TaskSpec(
                id="T1",
                layer=Layer.RESEARCH,
                payload={"query": "map state graph architecture"},
            ),
            TaskSpec(
                id="T2",
                layer=Layer.PROCESSING,
                payload={"action": "process-demo"},
                depends_on=["T1"],
            ),
        ],
    )

    print(json.dumps(state.to_dict(), indent=2))
    return 0 if state.status == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
