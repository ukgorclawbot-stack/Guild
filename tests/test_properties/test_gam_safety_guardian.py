"""Property-based tests for GAM Safety Guardian."""

import importlib.util
import sys
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_TYPES_PATH = _ROOT / "core" / "gam" / "types.py"
_GUARDIAN_PATH = _ROOT / "core" / "gam" / "safety_guardian.py"

_types_spec = importlib.util.spec_from_file_location("gam_types", _TYPES_PATH)
_types_module = importlib.util.module_from_spec(_types_spec)
assert _types_spec and _types_spec.loader
sys.modules[_types_spec.name] = _types_module
_types_spec.loader.exec_module(_types_module)

_guardian_spec = importlib.util.spec_from_file_location(
    "gam_safety_guardian", _GUARDIAN_PATH
)
_guardian_module = importlib.util.module_from_spec(_guardian_spec)
assert _guardian_spec and _guardian_spec.loader
sys.modules[_guardian_spec.name] = _guardian_module
_guardian_spec.loader.exec_module(_guardian_module)

Action = _types_module.Action
SafetyGuardian = _guardian_module.SafetyGuardian


# Feature: game-automation-maximization, Property 31: Safety Action Prevention
@given(unsafe_flag=st.booleans())
@settings(max_examples=100, deadline=None)
def test_safety_action_prevention_property(unsafe_flag):
    guardian = SafetyGuardian()
    action = Action(action_type="move", parameters={"unsafe": unsafe_flag})
    result = guardian.enforce(action)
    if unsafe_flag:
        assert result["allowed"] is False
        assert guardian.incidents
    else:
        assert result["allowed"] is True


# Feature: game-automation-maximization, Property 32: Graceful Error Recovery
@given(error_code=st.text(min_size=1, max_size=6))
@settings(max_examples=100, deadline=None)
def test_graceful_error_recovery_property(error_code):
    guardian = SafetyGuardian()
    start = time.monotonic()
    response = guardian.recover({"error": error_code})
    elapsed = time.monotonic() - start
    assert elapsed <= 0.1
    assert response["within_sla"] is True


# Feature: game-automation-maximization, Property 33: Clear Escalation Procedures
@given(reason=st.text(min_size=1, max_size=8))
@settings(max_examples=100, deadline=None)
def test_clear_escalation_procedures_property(reason):
    guardian = SafetyGuardian()
    action = Action(action_type="attack")
    entry = guardian.escalate(action, {"reason": reason})
    assert entry in guardian.escalations
    assert entry["action"] == "attack"


# Feature: game-automation-maximization, Property 34: Comprehensive Audit Logging
@given(decision_id=st.text(min_size=1, max_size=8))
@settings(max_examples=100, deadline=None)
def test_comprehensive_audit_logging_property(decision_id):
    guardian = SafetyGuardian()
    action = Action(action_type="defend")
    entry = guardian.audit(action, decision_id=decision_id)
    assert entry in guardian.audit_events
    assert entry["decision_id"] == decision_id


# Feature: game-automation-maximization, Property 35: Progressive Safety Measures
@given(risk_level=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_progressive_safety_measures_property(risk_level):
    guardian = SafetyGuardian()
    action = Action(action_type="move", parameters={})
    updated = guardian.apply_progressive_safety(action, risk_level)
    assert updated.parameters["risk_level"] == risk_level
    if risk_level > 0.7:
        assert updated.parameters.get("safe_mode") is True


# Feature: game-automation-maximization, Property 36: High Availability Guarantee
@given(heartbeat_ok=st.booleans())
@settings(max_examples=100, deadline=None)
def test_high_availability_guarantee_property(heartbeat_ok):
    guardian = SafetyGuardian()
    assert guardian.ensure_availability(heartbeat_ok) is heartbeat_ok
