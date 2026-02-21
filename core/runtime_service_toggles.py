from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Dict


class RuntimeServiceToggles:
    def __init__(self, state_file: Path, defaults: Dict[str, bool]) -> None:
        self._state_file = Path(state_file)
        self._lock = threading.Lock()
        self._defaults = {str(k): bool(v) for k, v in defaults.items()}
        self._state = dict(self._defaults)
        self._load()

    def _load(self) -> None:
        try:
            if not self._state_file.exists():
                return
            payload = json.loads(self._state_file.read_text(encoding="utf-8"))
            services = payload.get("services") if isinstance(payload, dict) else None
            if not isinstance(services, dict):
                return
            for key in self._defaults:
                if key in services:
                    self._state[key] = bool(services.get(key))
        except Exception:
            return

    def _persist_unlocked(self) -> None:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {"services": dict(self._state)}
        self._state_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def snapshot(self) -> Dict[str, bool]:
        with self._lock:
            return dict(self._state)

    def is_enabled(self, service_id: str) -> bool:
        with self._lock:
            if service_id not in self._state:
                raise KeyError(service_id)
            return bool(self._state[service_id])

    def set_enabled(self, service_id: str, enabled: bool) -> bool:
        with self._lock:
            if service_id not in self._state:
                raise KeyError(service_id)
            normalized = bool(enabled)
            changed = self._state[service_id] != normalized
            self._state[service_id] = normalized
            self._persist_unlocked()
            return changed

    def ensure(self, service_id: str, default: bool) -> None:
        with self._lock:
            if service_id in self._state:
                return
            self._state[service_id] = bool(default)
            self._defaults[service_id] = bool(default)
            self._persist_unlocked()
