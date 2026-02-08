"""API tests for local agent and tool catalog endpoints."""

import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from core.managers import ManagerHub
from core.web_server import create_app


def _make_client(tmp_dir: Path) -> TestClient:
    prev_auth_mode = os.environ.get("AAS_AUTH_MODE")
    prev_api_token = os.environ.get("AAS_API_TOKEN")
    prev_api_tokens = os.environ.get("AAS_API_TOKENS")

    os.environ["AAS_TOOL_CATALOG_FILE"] = str(tmp_dir / "tool_catalog.json")
    os.environ["AAS_LOCAL_AGENT_PID_FILE"] = str(tmp_dir / "local_agent.pid")
    os.environ["AAS_AUTH_MODE"] = "disabled"
    os.environ.pop("AAS_API_TOKEN", None)
    os.environ.pop("AAS_API_TOKENS", None)
    try:
        hub = ManagerHub.create()
        app = create_app(hub)
        return TestClient(app)
    finally:
        if prev_auth_mode is None:
            os.environ.pop("AAS_AUTH_MODE", None)
        else:
            os.environ["AAS_AUTH_MODE"] = prev_auth_mode
        if prev_api_token is None:
            os.environ.pop("AAS_API_TOKEN", None)
        else:
            os.environ["AAS_API_TOKEN"] = prev_api_token
        if prev_api_tokens is None:
            os.environ.pop("AAS_API_TOKENS", None)
        else:
            os.environ["AAS_API_TOKENS"] = prev_api_tokens


def test_local_agent_status_endpoint():
    with tempfile.TemporaryDirectory() as temp_dir:
        client = _make_client(Path(temp_dir))
        response = client.get("/local-agent/status")
        assert response.status_code == 200
        payload = response.json()
        assert "status" in payload
        assert "available" in payload


def test_tool_catalog_crud():
    with tempfile.TemporaryDirectory() as temp_dir:
        client = _make_client(Path(temp_dir))
        tool_payload = {"tool_id": "tool_1", "name": "Tool One", "owner": "ops"}
        create = client.post("/tools/catalog", json=tool_payload)
        assert create.status_code == 200
        created = create.json()
        assert created["tool_id"] == "tool_1"

        list_resp = client.get("/tools/catalog")
        assert list_resp.status_code == 200
        tools = list_resp.json()["tools"]
        assert any(tool["tool_id"] == "tool_1" for tool in tools)

        status_resp = client.post(
            "/tools/catalog/tool_1/status", json={"status": "approved"}
        )
        assert status_resp.status_code == 200
        assert status_resp.json()["status"] == "approved"

        get_resp = client.get("/tools/catalog/tool_1")
        assert get_resp.status_code == 200
        assert get_resp.json()["owner"] == "ops"
