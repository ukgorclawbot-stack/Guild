"""Action logging utilities for game automation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger


@dataclass(frozen=True)
class ActionLogEntry:
    timestamp: str
    action: str
    category: str
    payload: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    context: Optional[Dict[str, Any]] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "action": self.action,
            "category": self.category,
            "payload": self.payload,
            "result": self.result,
            "context": self.context,
        }


class ActionLogger:
    """Append-only JSONL action logger."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, entry: ActionLogEntry) -> None:
        try:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry.as_dict()) + "\n")
        except Exception as exc:
            logger.warning(f"Failed to write action log: {exc}")

    @staticmethod
    def build_entry(
        action: str,
        category: str,
        payload: Dict[str, Any],
        result: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ActionLogEntry:
        return ActionLogEntry(
            timestamp=datetime.utcnow().isoformat(),
            action=action,
            category=category,
            payload=payload,
            result=result,
            context=context,
        )
