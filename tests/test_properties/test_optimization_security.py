"""Property-based tests for optimization security helpers."""

import importlib.util
import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_SECURITY_PATH = _ROOT / "core" / "optimization" / "security_manager.py"

_security_spec = importlib.util.spec_from_file_location(
    "optimization_security_manager", _SECURITY_PATH
)
_security_module = importlib.util.module_from_spec(_security_spec)
assert _security_spec and _security_spec.loader
sys.modules[_security_spec.name] = _security_module
_security_spec.loader.exec_module(_security_module)

OptimizationSecurityManager = _security_module.OptimizationSecurityManager


# Feature: optimization-plan, Property 36: Security Preservation During Optimization
@given(encryption=st.booleans(), auth=st.booleans())
@settings(max_examples=50, deadline=None)
def test_security_preservation_property(encryption: bool, auth: bool):
    manager = OptimizationSecurityManager()
    report = manager.validate_protocol_security(encryption, auth)
    assert report.ok is (encryption and auth)


# Feature: optimization-plan, Property 37: Connection Pool Security
@given(
    max_conn=st.integers(min_value=1, max_value=10),
    active=st.integers(min_value=0, max_value=12),
)
@settings(max_examples=50, deadline=None)
def test_connection_pool_security_property(max_conn: int, active: int):
    manager = OptimizationSecurityManager()
    report = manager.validate_connection_pool_security(max_conn, active)
    if active > max_conn:
        assert report.ok is False
    else:
        assert report.ok is True


# Feature: optimization-plan, Property 38: Cache Security Compliance
@given(has_secret=st.booleans())
@settings(max_examples=50, deadline=None)
def test_cache_security_compliance_property(has_secret: bool):
    manager = OptimizationSecurityManager()
    entry = {"key": "value"}
    if has_secret:
        entry["token"] = "secret"
    report = manager.validate_cache_security(entry)
    if has_secret:
        assert report.ok is False
    else:
        assert report.ok is True


# Feature: optimization-plan, Property 40: Security Remediation Paths
@given(vuln_id=st.text(min_size=1, max_size=8))
@settings(max_examples=20, deadline=None)
def test_security_remediation_paths_property(vuln_id: str):
    manager = OptimizationSecurityManager()
    result = manager.remediate_vulnerability(vuln_id)
    assert result["vuln_id"] == vuln_id
    assert result["status"] == "remediated"
