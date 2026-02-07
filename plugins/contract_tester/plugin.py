"""
Contract Tester - wraps manifest validation helpers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from core.plugin_manifest import load_manifest_report


@dataclass
class ContractState:
    initialized: bool = False


class ContractTesterPlugin:
    id = "contract_tester"
    version = "0.1.0"
    capabilities = [
        "contract.validate",
        "contract.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = ContractState()

    def commands(self) -> Dict[str, Any]:
        return {
            "contract.validate": self.validate_manifest,
            "contract.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {"ok": True, "plugin": self.id, "initialized": self.state.initialized}

    def validate_manifest(self, path: str) -> Dict[str, Any]:
        if not path:
            return {"ok": False, "error": "path is required"}
        manifest, errors, warnings = load_manifest_report(path)
        self.state.initialized = True
        return {
            "ok": manifest is not None and not errors,
            "manifest": manifest,
            "errors": errors,
            "warnings": warnings,
        }


def register(hub: Optional[Any] = None) -> ContractTesterPlugin:
    return ContractTesterPlugin(hub)
