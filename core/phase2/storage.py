"""Lightweight JSONL storage for Phase 2 baseline services."""

from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional


class JsonlStore:
    """Append-only JSONL store with basic read helpers."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def append(self, record: Dict[str, Any]) -> Dict[str, Any]:
        serialized = json.dumps(record, ensure_ascii=True)
        with self._lock:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(serialized + "\n")
        return record

    def read_recent(self, limit: int = 1000) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            with self._lock:
                lines = self.path.read_text(encoding="utf-8").splitlines()
        except Exception:
            return []
        records: List[Dict[str, Any]] = []
        for line in lines[-limit:]:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return records

    def latest(self) -> Optional[Dict[str, Any]]:
        records = self.read_recent(limit=1)
        return records[0] if records else None
