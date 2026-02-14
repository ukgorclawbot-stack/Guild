from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "validate_agent_interop_contract.py"
_SPEC = importlib.util.spec_from_file_location("validate_agent_interop_contract", SCRIPT_PATH)
assert _SPEC and _SPEC.loader
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _MODULE
_SPEC.loader.exec_module(_MODULE)


def _build_protocol_doc(version: str) -> str:
    request_fields = "\n".join(
        f"- `{field}`" for field in sorted(_MODULE.EXPECTED_REQUEST_FIELDS)
    )
    response_fields = "\n".join(
        f"- `{field}`" for field in sorted(_MODULE.EXPECTED_RESPONSE_FIELDS)
    )
    statuses = "\n".join(f"- `{value}`" for value in sorted(_MODULE.EXPECTED_STATUS_ENUM))
    return f"""# Agent Interop Protocol V1

Protocol Version: `{version}`

## Core request fields
{request_fields}

## Core response fields
{response_fields}

## Status enum
{statuses}

## Compatibility
- Unknown fields should be ignored, not rejected.
"""


def test_canonical_protocol_version_accepts_semver_patch() -> None:
    assert _MODULE._canonical_protocol_version("1.0") == (1, 0)
    assert _MODULE._canonical_protocol_version("1.0.0") == (1, 0)
    assert _MODULE._canonical_protocol_version("v1.0.7") == (1, 0)
    assert _MODULE._canonical_protocol_version("1") is None
    assert _MODULE._canonical_protocol_version("x.y.z") is None


def test_parse_protocol_file_accepts_1_0_0(tmp_path: Path) -> None:
    protocol_file = tmp_path / "AGENT_INTEROP_V1.md"
    protocol_file.write_text(_build_protocol_doc("1.0.0"), encoding="utf-8")

    report = _MODULE._parse_protocol_file(protocol_file)
    assert report.exists is True
    assert report.errors == []


def test_parse_protocol_file_rejects_major_version_change(tmp_path: Path) -> None:
    protocol_file = tmp_path / "AGENT_INTEROP_V1.md"
    protocol_file.write_text(_build_protocol_doc("2.0.0"), encoding="utf-8")

    report = _MODULE._parse_protocol_file(protocol_file)
    assert any(item.startswith("version_mismatch") for item in report.errors)
