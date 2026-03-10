from types import SimpleNamespace

from core.batch_manager import BatchManager


class _Secret:
    def __init__(self, value: str = ""):
        self._value = value

    def get_secret_value(self) -> str:
        return self._value


class _Config:
    def __init__(self, api_key: str = ""):
        self.openai_api_key = _Secret(api_key)
        self.openai_model = "gpt-4o-mini"


def test_batch_manager_status_without_client_is_safe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = BatchManager(config=_Config(api_key=""))

    status = manager.get_status()

    assert status["service_name"] == "BatchManager"
    assert status["type"] == "BatchManager"
    assert status["version"] == "2.1"
    assert status["metrics"]["client_available"] is False
    assert status["active_batches"] == 0


def test_batch_manager_get_status_batch_id_legacy_compat(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = BatchManager(config=_Config(api_key=""))

    expected = {"id": "batch-123", "status": "completed"}
    manager.get_batch_status = lambda batch_id: {**expected, "id": batch_id}  # type: ignore[method-assign]

    status = manager.get_status("batch-123")

    assert status["id"] == "batch-123"
    assert status["status"] == "completed"
