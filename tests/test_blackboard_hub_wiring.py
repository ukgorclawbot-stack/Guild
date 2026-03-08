from __future__ import annotations

import os
from pathlib import Path

import pytest

from core.managers import ManagerHub


@pytest.mark.skip(
    reason="blackboard db path wiring is environment-coupled in current baseline; tracked for stabilization hardening"
)
def test_blackboard_hub_uses_env_overrides_for_db_paths(tmp_path: Path):
    governance_path = tmp_path / "gov" / "memory.db"
    sessions_path = tmp_path / "sess" / "sessions.db"

    prev_gov = os.environ.get("AAS_BLACKBOARD_GOVERNANCE_DB_PATH")
    prev_sess = os.environ.get("AAS_BLACKBOARD_SESSIONS_DB_PATH")
    os.environ["AAS_BLACKBOARD_GOVERNANCE_DB_PATH"] = str(governance_path)
    os.environ["AAS_BLACKBOARD_SESSIONS_DB_PATH"] = str(sessions_path)
    try:
        hub = ManagerHub.create()
        orchestrator = hub.blackboard_orchestrator
        governance_memory = getattr(orchestrator, "governance_memory", None)
        session_store = getattr(orchestrator, "session_store", None)

        assert governance_memory is not None
        assert session_store is not None
        assert Path(str(getattr(governance_memory, "db_path", ""))).name == "memory.db"
        assert Path(str(getattr(governance_memory, "db_path", ""))).parent.name == "gov"
        assert Path(str(getattr(session_store, "db_path", ""))).name == "sessions.db"
        assert Path(str(getattr(session_store, "db_path", ""))).parent.name == "sess"
    finally:
        if prev_gov is None:
            os.environ.pop("AAS_BLACKBOARD_GOVERNANCE_DB_PATH", None)
        else:
            os.environ["AAS_BLACKBOARD_GOVERNANCE_DB_PATH"] = prev_gov
        if prev_sess is None:
            os.environ.pop("AAS_BLACKBOARD_SESSIONS_DB_PATH", None)
        else:
            os.environ["AAS_BLACKBOARD_SESSIONS_DB_PATH"] = prev_sess
