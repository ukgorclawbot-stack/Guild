from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import requests


class MyFortressClient:
    """HTTP client shim for MyFortress service."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: float = 10.0,
    ) -> None:
        self.base_url = (
            base_url
            or os.getenv("MYFORTRESS_URL")
            or os.getenv("HOMEGATEWAY_URL")
            or "http://127.0.0.1:8100"
        ).rstrip("/")
        self.api_key = api_key or os.getenv("HOMEGATEWAY_API_KEY")
        self.timeout_s = timeout_s

    def _headers(self) -> Dict[str, str]:
        headers = {}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    def health(self) -> Dict[str, Any]:
        return self._get("/health")

    def snapshot(
        self,
        *,
        include_home_assistant: bool = True,
        include_frigate: bool = False,
        include_frigate_cameras: bool = False,
        home_assistant_entities: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        payload = {
            "include_home_assistant": include_home_assistant,
            "include_frigate": include_frigate,
            "include_frigate_cameras": include_frigate_cameras,
            "home_assistant_entities": home_assistant_entities or [],
        }
        return self._post("/snapshot", payload)

    def apply_device_control(self, control: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply a HomeDeviceControl contract to MyFortress Home Assistant service.
        """
        device_id = control.get("deviceId", "")
        action = control.get("action")
        value = control.get("value")

        domain, entity_id = self._split_device_id(device_id)
        if not domain or not entity_id:
            return {"success": False, "error": f"Invalid deviceId: {device_id}"}

        service, data = self._map_action(action, entity_id, value)
        if not service:
            return {"success": False, "error": f"Unsupported action: {action}"}

        payload = {"domain": domain, "service": service, "data": data}
        return self._post("/home-assistant/service", payload)

    def _map_action(
        self, action: Optional[str], entity_id: str, value: Any
    ) -> Tuple[Optional[str], Dict[str, Any]]:
        data = {"entity_id": entity_id}
        if action == "turn_on":
            return "turn_on", data
        if action == "turn_off":
            return "turn_off", data
        if action == "set_brightness":
            data["brightness"] = value
            return "turn_on", data
        if action == "set_temperature":
            data["temperature"] = value
            return "set_temperature", data
        return None, data

    @staticmethod
    def _split_device_id(device_id: str) -> Tuple[Optional[str], Optional[str]]:
        if "." not in device_id:
            return None, None
        parts = device_id.split(".", 1)
        return parts[0], device_id

    @staticmethod
    def build_device_control(
        device_id: str, action: str, value: Any = None
    ) -> Dict[str, Any]:
        return {
            "schemaName": "HomeDeviceControl",
            "schemaVersion": "1.0.0",
            "deviceId": device_id,
            "action": action,
            "value": value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _get(self, path: str) -> Dict[str, Any]:
        try:
            resp = requests.get(
                f"{self.base_url}{path}",
                headers=self._headers(),
                timeout=self.timeout_s,
            )
            resp.raise_for_status()
            return {"success": True, "data": resp.json()}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            resp = requests.post(
                f"{self.base_url}{path}",
                json=payload,
                headers=self._headers(),
                timeout=self.timeout_s,
            )
            resp.raise_for_status()
            return {"success": True, "data": resp.json()}
        except Exception as exc:
            return {"success": False, "error": str(exc)}
