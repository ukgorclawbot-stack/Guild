"""Integration tests for GAM GameOrchestrator."""

import importlib.util
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_ORCH_PATH = _ROOT / "core" / "gam" / "game_orchestrator.py"

_orch_spec = importlib.util.spec_from_file_location("gam_game_orchestrator", _ORCH_PATH)
_orch_module = importlib.util.module_from_spec(_orch_spec)
assert _orch_spec and _orch_spec.loader
sys.modules[_orch_spec.name] = _orch_module
_orch_spec.loader.exec_module(_orch_module)

GameOrchestrator = _orch_module.GameOrchestrator


def test_gam_orchestrator_cycle_integration():
    orchestrator = GameOrchestrator()
    result = orchestrator.run_cycle({"frame_id": "frame_1", "resolution": "1280x720"})
    assert "state" in result
    assert "decision" in result
    assert "result" in result
    assert result["result"]["status"] == "executed"
