"""Tests for omnidirectional dashboard bootstrap script."""

from __future__ import annotations

import json
from pathlib import Path

from monitoring.scripts.bootstrap_omnidirectional_dashboard import (
    bootstrap_dashboard,
    build_dashboard_payload,
)


def test_build_dashboard_payload_shape() -> None:
    payload = build_dashboard_payload()

    assert "dashboard" in payload
    assert payload["overwrite"] is True

    dashboard = payload["dashboard"]
    assert dashboard["uid"] == "omnidirectional-intelligence"
    assert dashboard["title"] == "Omnidirectional Intelligence"
    assert isinstance(dashboard["panels"], list)
    assert len(dashboard["panels"]) >= 8


def test_bootstrap_dashboard_writes_json(tmp_path: Path) -> None:
    target = tmp_path / "omnidirectional-intelligence.json"

    output = bootstrap_dashboard(target)

    assert output == target
    assert target.exists()

    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["dashboard"]["uid"] == "omnidirectional-intelligence"
    panel_titles = [panel["title"] for panel in payload["dashboard"]["panels"]]
    assert "Work Packet Events / 5m" in panel_titles
    assert "Pattern Severity Trend" in panel_titles
