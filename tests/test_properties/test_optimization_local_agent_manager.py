"""Property-based tests for local agent management and tool catalog."""

import os
import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from core.local_agent_manager import LocalAgentManager
from core.tool_catalog import ToolCatalog


# Feature: optimization-plan, Property 41: Local Agent Lifecycle Control
@given(
    host=st.text(min_size=1, max_size=12),
    port=st.integers(min_value=1024, max_value=65535),
)
@settings(max_examples=50, deadline=None)
def test_local_agent_lifecycle_control_property(host: str, port: int):
    with tempfile.TemporaryDirectory() as temp_dir:
        pid_file = Path(temp_dir) / "local_agent.pid"
        original = os.environ.get("AAS_LOCAL_AGENT_PID_FILE")
        os.environ["AAS_LOCAL_AGENT_PID_FILE"] = str(pid_file)
        try:
            manager = LocalAgentManager(workspace_root=Path(temp_dir))
            status = manager.status(host=host, port=port, check_http=False)
            assert status["host"] == host
            assert status["port"] == port
            assert status["status"] in {"running", "stopped"}
        finally:
            if original is None:
                os.environ.pop("AAS_LOCAL_AGENT_PID_FILE", None)
            else:
                os.environ["AAS_LOCAL_AGENT_PID_FILE"] = original


# Feature: optimization-plan, Property 42: Tunnel Status Tracking
@given(
    provider=st.text(min_size=1, max_size=8),
    status=st.sampled_from(["active", "stopped"]),
)
@settings(max_examples=50, deadline=None)
def test_tunnel_status_tracking_property(provider: str, status: str):
    manager = LocalAgentManager(workspace_root=".")
    payload = manager.record_tunnel_status(provider, status, url="http://example")
    assert manager.last_tunnel_status == payload
    assert payload["provider"] == provider


# Feature: optimization-plan, Property 43: Tool Catalog Preservation
@given(
    tool_id=st.text(min_size=1, max_size=10),
    owner=st.text(min_size=1, max_size=10),
)
@settings(max_examples=50, deadline=None)
def test_tool_catalog_preservation_property(tool_id: str, owner: str):
    with tempfile.TemporaryDirectory() as temp_dir:
        catalog_path = Path(temp_dir) / "tool_catalog.json"
        catalog = ToolCatalog(path=catalog_path)
        tool = catalog.add_tool(tool_id=tool_id, name=tool_id, owner=owner)
        assert tool["tool_id"] == tool_id
        reloaded = ToolCatalog(path=catalog_path)
        fetched = reloaded.get_tool(tool_id)
        assert fetched is not None
        assert fetched["owner"] == owner
