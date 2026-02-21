from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from core.managers import ManagerHub
from core.web_server import create_app


def _make_client(tmp_dir: Path) -> TestClient:
    prev_auth_mode = os.environ.get("AAS_AUTH_MODE")
    prev_token = os.environ.get("AAS_API_TOKEN")
    prev_tokens = os.environ.get("AAS_API_TOKENS")
    prev_toggle_file = os.environ.get("AAS_RUNTIME_SERVICE_TOGGLES_FILE")

    os.environ["AAS_AUTH_MODE"] = "disabled"
    os.environ.pop("AAS_API_TOKEN", None)
    os.environ.pop("AAS_API_TOKENS", None)
    os.environ["AAS_RUNTIME_SERVICE_TOGGLES_FILE"] = str(
        tmp_dir / "runtime_service_toggles.json"
    )

    try:
        hub = ManagerHub.create()
        app = create_app(hub)
        return TestClient(app)
    finally:
        if prev_auth_mode is None:
            os.environ.pop("AAS_AUTH_MODE", None)
        else:
            os.environ["AAS_AUTH_MODE"] = prev_auth_mode
        if prev_token is None:
            os.environ.pop("AAS_API_TOKEN", None)
        else:
            os.environ["AAS_API_TOKEN"] = prev_token
        if prev_tokens is None:
            os.environ.pop("AAS_API_TOKENS", None)
        else:
            os.environ["AAS_API_TOKENS"] = prev_tokens
        if prev_toggle_file is None:
            os.environ.pop("AAS_RUNTIME_SERVICE_TOGGLES_FILE", None)
        else:
            os.environ["AAS_RUNTIME_SERVICE_TOGGLES_FILE"] = prev_toggle_file


def test_runtime_service_automations_are_exposed() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        client = _make_client(Path(temp_dir))
        response = client.get("/bot/api/automations")
        assert response.status_code == 200
        automations = response.json().get("automations", [])
        ids = {item.get("id") for item in automations}
        assert "batch_auto_monitor" in ids
        assert "github_loop" in ids
        assert "ws_broadcaster" in ids
        assert "maintenance_loop" in ids
        by_id = {item.get("id"): item for item in automations}
        for service_id in (
            "batch_auto_monitor",
            "github_loop",
            "ws_broadcaster",
            "maintenance_loop",
        ):
            payload = by_id[service_id]
            assert "estimated_cpu_pct" in payload
            assert "estimated_ram_mb" in payload
            assert float(payload["estimated_cpu_pct"]) >= 0.0
            assert float(payload["estimated_ram_mb"]) >= 0.0


def test_runtime_service_automation_toggle_persists() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        client = _make_client(Path(temp_dir))

        update = client.put("/bot/api/automations/github_loop", json={"enabled": False})
        assert update.status_code == 200
        assert update.json().get("ok") is True

        response = client.get("/bot/api/automations")
        assert response.status_code == 200
        automations = {
            item.get("id"): item for item in response.json().get("automations", [])
        }
        assert automations["github_loop"]["enabled"] is False
