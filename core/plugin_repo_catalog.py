from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger


DEFAULT_REPO_CATALOG_PATH = Path("plugins/repositories.json")


@dataclass
class PluginRepoEntry:
    plugin_id: str
    url: str
    ref: str = "main"
    description: str = ""
    auto_update: bool = False
    mimic_analysis: bool = True
    tags: List[str] = field(default_factory=list)
    chimera_name: Optional[str] = None
    chimera_parents: List[str] = field(default_factory=list)
    chimera_mode: str = "sequential"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PluginRepoEntry":
        return cls(
            plugin_id=data.get("id") or data.get("plugin_id") or "",
            url=data.get("url") or "",
            ref=data.get("ref") or "main",
            description=data.get("description") or "",
            auto_update=bool(data.get("auto_update", False)),
            mimic_analysis=bool(data.get("mimic_analysis", True)),
            tags=list(data.get("tags") or []),
            chimera_name=data.get("chimera_name"),
            chimera_parents=list(data.get("chimera_parents") or []),
            chimera_mode=data.get("chimera_mode") or "sequential",
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.plugin_id,
            "url": self.url,
            "ref": self.ref,
            "description": self.description,
            "auto_update": self.auto_update,
            "mimic_analysis": self.mimic_analysis,
            "tags": self.tags,
            "chimera_name": self.chimera_name,
            "chimera_parents": self.chimera_parents,
            "chimera_mode": self.chimera_mode,
        }


class PluginRepoCatalog:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = path or DEFAULT_REPO_CATALOG_PATH

    def load(self) -> List[PluginRepoEntry]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Failed to read repo catalog {self.path}: {exc}")
            return []

        plugins = []
        if isinstance(data, list):
            plugins = data
        elif isinstance(data, dict):
            plugins = data.get("plugins", [])

        entries: List[PluginRepoEntry] = []
        for raw in plugins:
            if not isinstance(raw, dict):
                continue
            entry = PluginRepoEntry.from_dict(raw)
            if entry.plugin_id and entry.url:
                entries.append(entry)
        return entries

    def list(self) -> List[PluginRepoEntry]:
        return self.load()

    def get(self, plugin_id: str) -> Optional[PluginRepoEntry]:
        for entry in self.load():
            if entry.plugin_id == plugin_id:
                return entry
        return None

    def save(self, entries: List[PluginRepoEntry]) -> None:
        payload = {
            "version": 1,
            "plugins": [entry.to_dict() for entry in entries],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
