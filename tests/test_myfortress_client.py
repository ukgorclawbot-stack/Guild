from __future__ import annotations

from core.integrations.myfortress_client import MyFortressClient


def test_map_action_turn_off_maps_correct_service() -> None:
    client = MyFortressClient(base_url="http://localhost:8100")
    service, data = client._map_action("turn_off", "light.office", None)
    assert service == "turn_off"
    assert data == {"entity_id": "light.office"}


def test_apply_device_control_turn_off_calls_turn_off_service(monkeypatch) -> None:
    client = MyFortressClient(base_url="http://localhost:8100")
    captured: dict[str, object] = {}

    def fake_post(path: str, payload: dict[str, object]) -> dict[str, object]:
        captured["path"] = path
        captured["payload"] = payload
        return {"success": True, "data": {"ok": True}}

    monkeypatch.setattr(client, "_post", fake_post)
    result = client.apply_device_control(
        {
            "schemaName": "HomeDeviceControl",
            "schemaVersion": "1.0.0",
            "deviceId": "light.office",
            "action": "turn_off",
            "value": None,
        }
    )

    assert result["success"] is True
    payload = captured["payload"]
    assert isinstance(payload, dict)
    assert payload.get("service") == "turn_off"
