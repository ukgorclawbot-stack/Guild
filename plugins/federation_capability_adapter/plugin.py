"""
Federation Capability Adapter Plugin

Exposes top-5 mined capabilities as federation-wide capabilities accessible
across all repos (Guild, Library, Merlin, Maelstrom, MyFortress, Workbench, AndroidApp).

Capabilities:
- federation.capability.build_validation (from Workbench)
- federation.capability.log_export (from Workbench)
- federation.capability.log_share (from Workbench)
- federation.capability.operation_state (from Merlin)

Source functions are imported dynamically to avoid tight coupling.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any, Dict, Optional


class FederationCapabilityAdapter:
    id = "federation_capability_adapter"
    version = "0.1.0"
    capabilities = [
        "federation.capability.build_validation",
        "federation.capability.log_export",
        "federation.capability.log_share",
        "federation.capability.operation_state",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.workspace_root = self._resolve_workspace_root()
        self._loaded_modules: Dict[str, Any] = {}

    def commands(self) -> Dict[str, Any]:
        return {
            "federation.capability.build_validation": self.build_validation,
            "federation.capability.log_export": self.log_export,
            "federation.capability.log_share": self.log_share,
            "federation.capability.operation_state": self.operation_state,
        }

    def health(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "plugin": self.id,
            "version": self.version,
            "workspace_root": str(self.workspace_root),
            "capabilities": self.capabilities,
        }

    def build_validation(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Federation capability: Validate build configurations.
        Delegates to Workbench https_release_enforcer plugin.
        """
        operation = request.get("operation", "validate")
        
        try:
            enforcer = self._load_workbench_enforcer()
            if not enforcer:
                return {
                    "ok": False,
                    "error": "Workbench https_release_enforcer not available",
                }

            if operation == "validate":
                config = request.get("config")
                valid, violations = enforcer.validate_build_configuration(config)
                return {
                    "ok": True,
                    "valid": valid,
                    "violations": [
                        {"severity": v.get("severity", "error"), "message": str(v)}
                        for v in violations
                    ],
                }
            elif operation == "get_policy":
                url = request.get("url")
                if not url:
                    return {"ok": False, "error": "url required for get_policy operation"}
                config = request.get("config")
                policy = enforcer.get_policy_for_url(url, config)
                return {"ok": True, "policy": policy}
            else:
                return {"ok": False, "error": f"Unknown operation: {operation}"}

        except Exception as e:
            return {"ok": False, "error": str(e)}

    def log_export(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Federation capability: Export logs.
        Delegates to Workbench log_export_manager plugin.
        """
        try:
            manager = self._load_workbench_log_manager()
            if not manager:
                return {
                    "ok": False,
                    "error": "Workbench log_export_manager not available",
                }

            log_filter = request.get("log_filter", {})
            export_format = request.get("export_format", "json")
            
            result = manager.export_logs(
                start_time=log_filter.get("start_time"),
                end_time=log_filter.get("end_time"),
                level=log_filter.get("level"),
                source=log_filter.get("source"),
                format=export_format,
            )

            return {
                "ok": result.success if hasattr(result, "success") else True,
                "export_path": getattr(result, "export_path", None),
                "export_id": getattr(result, "export_id", None),
                "log_count": getattr(result, "log_count", 0),
            }

        except Exception as e:
            return {"ok": False, "error": str(e)}

    def log_share(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Federation capability: Share exported logs.
        Delegates to Workbench log_export_manager plugin.
        """
        try:
            manager = self._load_workbench_log_manager()
            if not manager:
                return {
                    "ok": False,
                    "error": "Workbench log_export_manager not available",
                }

            export_result = request.get("export_result")
            if not export_result:
                return {"ok": False, "error": "export_result required for share operation"}

            share_options = request.get("share_options", {})
            
            result = manager.share_logs(export_result, share_options)

            return {
                "ok": result.get("shared", False),
                "share_result": {
                    "shared": result.get("shared", False),
                    "destination": result.get("destination"),
                    "share_url": result.get("share_url"),
                },
            }

        except Exception as e:
            return {"ok": False, "error": str(e)}

    def operation_state(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Federation capability: Manage operation request state.
        Delegates to Merlin test fixtures.
        """
        operation = request.get("operation", "reset")
        
        try:
            state_manager = self._load_merlin_state_manager()
            if not state_manager:
                return {
                    "ok": False,
                    "error": "Merlin operation state manager not available",
                }

            if operation == "reset":
                state_manager.reset_operation_request_state()
                return {"ok": True, "reset_count": 1}
            elif operation == "get":
                operation_id = request.get("operation_id")
                if not operation_id:
                    return {"ok": False, "error": "operation_id required for get operation"}
                state = state_manager.get_operation_state(operation_id)
                return {"ok": True, "state": state}
            elif operation == "set":
                operation_id = request.get("operation_id")
                state = request.get("state")
                if not operation_id or not state:
                    return {"ok": False, "error": "operation_id and state required for set operation"}
                state_manager.set_operation_state(operation_id, state)
                return {"ok": True}
            else:
                return {"ok": False, "error": f"Unknown operation: {operation}"}

        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _load_workbench_enforcer(self) -> Optional[Any]:
        """Dynamically load Workbench https_release_enforcer."""
        if "workbench_enforcer" in self._loaded_modules:
            return self._loaded_modules["workbench_enforcer"]

        plugin_path = (
            self.workspace_root
            / "AaroneousAutomationSuite"
            / "Workbench"
            / "plugins"
            / "https_release_enforcer.py"
        )
        
        if not plugin_path.exists():
            return None

        try:
            spec = importlib.util.spec_from_file_location("https_release_enforcer", plugin_path)
            if not spec or not spec.loader:
                return None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            # Assume plugin has a class matching the pattern
            enforcer_class = getattr(module, "HttpsReleaseEnforcerPlugin", None)
            if enforcer_class:
                instance = enforcer_class()
                self._loaded_modules["workbench_enforcer"] = instance
                return instance
        except Exception:
            pass

        return None

    def _load_workbench_log_manager(self) -> Optional[Any]:
        """Dynamically load Workbench log_export_manager."""
        if "workbench_log_manager" in self._loaded_modules:
            return self._loaded_modules["workbench_log_manager"]

        plugin_path = (
            self.workspace_root
            / "AaroneousAutomationSuite"
            / "Workbench"
            / "plugins"
            / "log_export_manager.py"
        )
        
        if not plugin_path.exists():
            return None

        try:
            spec = importlib.util.spec_from_file_location("log_export_manager", plugin_path)
            if not spec or not spec.loader:
                return None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            manager_class = getattr(module, "LogExportManagerPlugin", None)
            if manager_class:
                instance = manager_class()
                self._loaded_modules["workbench_log_manager"] = instance
                return instance
        except Exception:
            pass

        return None

    def _load_merlin_state_manager(self) -> Optional[Any]:
        """Dynamically load Merlin operation state management."""
        if "merlin_state_manager" in self._loaded_modules:
            return self._loaded_modules["merlin_state_manager"]

        conftest_path = (
            self.workspace_root
            / "AaroneousAutomationSuite"
            / "Merlin"
            / "tests"
            / "conftest.py"
        )
        
        if not conftest_path.exists():
            return None

        try:
            spec = importlib.util.spec_from_file_location("merlin_conftest", conftest_path)
            if not spec or not spec.loader:
                return None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            # Wrap the function as a simple state manager
            reset_fn = getattr(module, "reset_operation_request_state", None)
            if reset_fn:
                manager = type("StateManager", (), {
                    "reset_operation_request_state": staticmethod(reset_fn),
                    "get_operation_state": lambda self, op_id: {},
                    "set_operation_state": lambda self, op_id, state: None,
                })()
                self._loaded_modules["merlin_state_manager"] = manager
                return manager
        except Exception:
            pass

        return None

    def _resolve_workspace_root(self) -> Path:
        env_root = Path.cwd()
        if self.hub and hasattr(self.hub, "workspace"):
            try:
                root = getattr(self.hub.workspace, "workspace_root", None)
                if root:
                    env_root = Path(root)
            except Exception:
                pass

        if env_root.name == "AaroneousAutomationSuite" and env_root.parent.exists():
            return env_root.parent
        return env_root


def register(hub: Optional[Any] = None) -> FederationCapabilityAdapter:
    return FederationCapabilityAdapter(hub)
