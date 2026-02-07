"""System-level property tests for GAM."""

import importlib.util
import sys
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_TYPES_PATH = _ROOT / "core" / "gam" / "types.py"
_ORCH_PATH = _ROOT / "core" / "gam" / "game_orchestrator.py"

_types_spec = importlib.util.spec_from_file_location("gam_types", _TYPES_PATH)
_types_module = importlib.util.module_from_spec(_types_spec)
assert _types_spec and _types_spec.loader
sys.modules[_types_spec.name] = _types_module
_types_spec.loader.exec_module(_types_module)

_orch_spec = importlib.util.spec_from_file_location("gam_game_orchestrator", _ORCH_PATH)
_orch_module = importlib.util.module_from_spec(_orch_spec)
assert _orch_spec and _orch_spec.loader
sys.modules[_orch_spec.name] = _orch_module
_orch_spec.loader.exec_module(_orch_module)

Action = _types_module.Action
GameOrchestrator = _orch_module.GameOrchestrator


# Feature: game-automation-maximization, Property 17.3: End-to-End System Resilience
@given(cycle_count=st.integers(min_value=1, max_value=5), unsafe=st.booleans())
@settings(max_examples=50, deadline=None)
def test_system_resilience_property(cycle_count, unsafe):
    orchestrator = GameOrchestrator()
    action = Action(action_type="noop", parameters={"unsafe": unsafe})
    start = time.monotonic()
    for _ in range(cycle_count):
        result = orchestrator.run_cycle(
            {"frame_id": "frame_sys", "resolution": "1280x720"},
            available_actions=[action],
        )
        assert "state" in result
        if unsafe:
            assert result.get("blocked") is True
        else:
            assert "result" in result
    elapsed = time.monotonic() - start
    assert elapsed <= 0.5
