import pytest

from plugins.merlin_service_adapter.plugin import MerlinServiceAdapter
from plugins.myfortress_service_adapter.plugin import MyFortressServiceAdapter
from plugins.service_http_adapter_base import ServiceHttpAdapterBase


class _StubHttpAdapter(ServiceHttpAdapterBase):
    service_dir = "Merlin"
    env_endpoint = "AAS_TEST_SERVICE_URL"
    default_http_endpoint = "http://localhost:9999"


def test_service_http_adapter_env_endpoint_precedence(monkeypatch: pytest.MonkeyPatch):
    adapter = _StubHttpAdapter()
    monkeypatch.setenv("AAS_TEST_SERVICE_URL", "http://env-endpoint:1234")

    manifest = {"interfaces": [{"type": "http", "endpoint": "http://manifest:7777"}]}
    endpoint = adapter._resolve_http_endpoint(manifest)

    assert endpoint == "http://env-endpoint:1234"


def test_merlin_info_uses_expected_fallback_order(monkeypatch: pytest.MonkeyPatch):
    adapter = MerlinServiceAdapter()
    calls: list[str] = []

    monkeypatch.setattr(adapter, "_load_service_manifest", lambda: {})
    monkeypatch.setattr(adapter, "_resolve_http_endpoint", lambda manifest: "http://service:8001")

    def fake_probe(endpoint, path):
        calls.append(path)
        return {"ok": path == "/system/info", "status": 200 if path == "/system/info" else 404}

    monkeypatch.setattr(adapter, "_probe_http", fake_probe)

    result = adapter.info()

    assert calls == ["/info", "/system/info"]
    assert result["ok"] is True
    assert result["endpoint"] == "http://service:8001"


def test_myfortress_info_uses_expected_fallback_order(monkeypatch: pytest.MonkeyPatch):
    adapter = MyFortressServiceAdapter()
    calls: list[str] = []

    monkeypatch.setattr(adapter, "_load_service_manifest", lambda: {})
    monkeypatch.setattr(adapter, "_resolve_http_endpoint", lambda manifest: "http://service:8080")

    def fake_probe(endpoint, path):
        calls.append(path)
        return {"ok": path == "/info", "status": 200 if path == "/info" else 404}

    monkeypatch.setattr(adapter, "_probe_http", fake_probe)

    result = adapter.info()

    assert calls == ["/system/info", "/info"]
    assert result["ok"] is True
    assert result["endpoint"] == "http://service:8080"


def test_capabilities_reads_manifest(monkeypatch: pytest.MonkeyPatch):
    adapter = MerlinServiceAdapter()
    monkeypatch.setattr(
        adapter,
        "_load_service_manifest",
        lambda: {"capabilities": ["merlin.health", "merlin.info"]},
    )

    result = adapter.capabilities_info()

    assert result == {"ok": True, "capabilities": ["merlin.health", "merlin.info"]}
