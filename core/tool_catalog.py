from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger


@dataclass
class ToolProposal:
    tool_id: str
    name: str
    owner: str
    status: str = "proposed"  # proposed, approved, disabled
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ToolCatalog:
    """Persistent catalog for proposed tools."""

    def __init__(self, path: Path | str | None = None) -> None:
        default_path = os.getenv("AAS_TOOL_CATALOG_FILE", "artifacts/tool_catalog.json")
        self.path = Path(path or default_path)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [asdict(tool) for tool in self._load()]

    def get_tool(self, tool_id: str) -> Optional[Dict[str, Any]]:
        for tool in self._load():
            if tool.tool_id == tool_id:
                return asdict(tool)
        return None

    def add_tool(
        self,
        tool_id: str,
        name: str,
        owner: str,
        status: str = "proposed",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        tools = self._load()
        for existing in tools:
            if existing.tool_id == tool_id:
                existing.name = name
                existing.owner = owner
                existing.status = status
                existing.metadata = metadata or {}
                existing.updated_at = datetime.now(timezone.utc).isoformat()
                self._save(tools)
                return asdict(existing)

        proposal = ToolProposal(
            tool_id=tool_id,
            name=name,
            owner=owner,
            status=status,
            metadata=metadata or {},
        )
        tools.append(proposal)
        self._save(tools)
        return asdict(proposal)

    def update_status(self, tool_id: str, status: str) -> Optional[Dict[str, Any]]:
        tools = self._load()
        for tool in tools:
            if tool.tool_id == tool_id:
                tool.status = status
                tool.updated_at = datetime.now(timezone.utc).isoformat()
                self._save(tools)
                return asdict(tool)
        return None

    def _load(self) -> List[ToolProposal]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Failed to read tool catalog: {exc}")
            return []
        tools = []
        for entry in data if isinstance(data, list) else []:
            if not isinstance(entry, dict):
                continue
            tools.append(
                ToolProposal(
                    tool_id=str(entry.get("tool_id", "")),
                    name=str(entry.get("name", "")),
                    owner=str(entry.get("owner", "")),
                    status=str(entry.get("status", "proposed")),
                    metadata=dict(entry.get("metadata", {})),
                    created_at=str(
                        entry.get("created_at", datetime.now(timezone.utc).isoformat())
                    ),
                    updated_at=str(
                        entry.get("updated_at", datetime.now(timezone.utc).isoformat())
                    ),
                )
            )
        return tools

    def _save(self, tools: List[ToolProposal]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = [asdict(tool) for tool in tools]
            self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning(f"Failed to write tool catalog: {exc}")
