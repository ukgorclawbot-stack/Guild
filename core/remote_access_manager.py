from __future__ import annotations

import json
import os
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.github_search import search_repositories
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)
from core.protocol_manager import ManagerProtocol


class RemoteAccessManager(ManagerProtocol, LifecycleStateMixin):
    """Audit and plan remote access capabilities for the local host."""

    def __init__(self, workspace_root: Path | str = "."):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.workspace_root = Path(workspace_root)
        self.artifacts_dir = Path("artifacts")
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        """Get manager status with health protocol compliance."""
        tools = self._scan_tools()
        capabilities = self._summarize_capabilities(tools)
        missing = [k for k, info in capabilities.items() if not info.get("present")]

        if len(missing) >= 4:
            health_status = HealthStatus.UNHEALTHY
        elif len(missing) > 0:
            health_status = HealthStatus.DEGRADED
        else:
            health_status = HealthStatus.HEALTHY

        payload = (
            StatusPayloadBuilder("RemoteAccessManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("tools_scanned", len(tools))
            .with_metric("missing_capabilities", len(missing))
            .build()
        )

        payload.update(
            {
                "type": "RemoteAccessManager",
                "version": "2.0",
                "workspace_root": str(self.workspace_root),
                "tools_scanned": len(tools),
                "missing_capabilities": missing,
            }
        )
        return payload

    def health_check(self) -> HealthCheckResult:
        """Return standardized health check result."""
        tools = self._scan_tools()
        capabilities = self._summarize_capabilities(tools)
        missing = [k for k, info in capabilities.items() if not info.get("present")]

        if len(missing) >= 4:
            status = HealthStatus.UNHEALTHY
            is_healthy = False
        elif len(missing) > 0:
            status = HealthStatus.DEGRADED
            is_healthy = False
        else:
            status = HealthStatus.HEALTHY
            is_healthy = True

        return (
            HealthCheckResult(
                status=status,
                is_healthy=is_healthy,
                message=f"tools={len(tools)}, missing={len(missing)}",
            )
            .add_check("tool_scan_completed", len(tools) > 0)
            .add_check("mesh_vpn_present", capabilities.get("mesh_vpn", {}).get("present", False))
            .add_check("remote_desktop_present", capabilities.get("remote_desktop", {}).get("present", False))
        )

    def audit(
        self,
        domain: Optional[str] = None,
        include_github: bool = False,
        github_query: Optional[str] = None,
        save: bool = True,
    ) -> Dict[str, Any]:
        report: Dict[str, Any] = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "domain": domain,
        }

        tools = self._scan_tools()
        report["tools"] = tools
        report["capabilities"] = self._summarize_capabilities(tools)
        report["missing_capabilities"] = [
            key
            for key, info in report["capabilities"].items()
            if not info.get("present")
        ]
        report["redundancy"] = self._redundancy_summary(report["capabilities"])
        report["oauth"] = self._detect_oauth()

        if domain:
            report["dns"] = self._check_dns(domain, tools)

        if include_github:
            query = github_query or "remote access self-hosted remote desktop"
            token = os.getenv("GITHUB_TOKEN") or os.getenv("GITHUB_PAT")
            report["github_search"] = search_repositories(
                query=query,
                token=token,
                per_page=6,
            )

        if save:
            self._write_report(report)

        return report

    def build_task_plan(self, report: Dict[str, Any]) -> List[Dict[str, str]]:
        missing = set(report.get("missing_capabilities", []))
        tasks: List[Dict[str, str]] = []

        if "mesh_vpn" in missing:
            tasks.append(
                {
                    "title": "Establish mesh VPN access for remote entry",
                    "description": "Validate Tailscale (or equivalent) install, auth, and device enrollment for the host.",
                    "priority": "High",
                }
            )
        if "remote_desktop" in missing:
            tasks.append(
                {
                    "title": "Add redundant remote desktop access",
                    "description": "Configure at least one self-hosted option (RustDesk/Sunshine/MeshCentral) for resilient remote GUI access.",
                    "priority": "High",
                }
            )
        if "remote_files" in missing:
            tasks.append(
                {
                    "title": "Enable secure remote file access",
                    "description": "Verify SSH/SFTP and SMB share availability over the trusted network (Tailscale or LAN).",
                    "priority": "Medium",
                }
            )
        if "reverse_proxy" in missing:
            tasks.append(
                {
                    "title": "Deploy reverse proxy for remote web access",
                    "description": "Add Nginx (or equivalent) front door with TLS and auth for remote web services.",
                    "priority": "Medium",
                }
            )
        if not report.get("oauth", {}).get("github_configured"):
            tasks.append(
                {
                    "title": "Confirm GitHub OAuth protection for remote web UI",
                    "description": "Ensure OAuth is enforced for remote web entry points (MeshCentral/portal).",
                    "priority": "Medium",
                }
            )

        return tasks

    def _write_report(self, report: Dict[str, Any]) -> None:
        try:
            self.artifacts_dir.mkdir(parents=True, exist_ok=True)
            path = self.artifacts_dir / "remote_access_audit.json"
            path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning(f"Failed to write remote access audit: {exc}")

    def _scan_tools(self) -> Dict[str, Dict[str, Any]]:
        catalog = self._tool_catalog()
        results = {}
        for tool in catalog:
            found_paths = []
            for candidate in tool.get("paths", []):
                path = self._resolve_path(candidate)
                if path and path.exists():
                    found_paths.append(str(path))
            status = "present" if found_paths else "missing"
            results[tool["id"]] = {
                "name": tool["name"],
                "status": status,
                "paths": found_paths,
                "capabilities": tool.get("capabilities", []),
            }
        return results

    def _summarize_capabilities(
        self, tools: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        capability_map = {
            "mesh_vpn": ["tailscale"],
            "remote_desktop": [
                "rustdesk_client",
                "rustdesk_server",
                "sunshine",
                "meshcentral",
            ],
            "remote_files": ["openssh", "smb_server"],
            "reverse_proxy": ["nginx"],
            "remote_web": ["meshcentral"],
        }
        summary = {}
        for capability, providers in capability_map.items():
            present = [
                tool_id
                for tool_id in providers
                if tools.get(tool_id, {}).get("status") == "present"
            ]
            summary[capability] = {
                "present": bool(present),
                "providers": present,
                "required": providers,
            }
        return summary

    def _redundancy_summary(self, capabilities: Dict[str, Any]) -> Dict[str, Any]:
        desktop_providers = capabilities.get("remote_desktop", {}).get("providers", [])
        file_providers = capabilities.get("remote_files", {}).get("providers", [])
        return {
            "remote_desktop_redundant": len(desktop_providers) >= 2,
            "remote_files_redundant": len(file_providers) >= 2,
        }

    def _detect_oauth(self) -> Dict[str, Any]:
        config_path = self._resolve_path(
            "C:\\MeshCentral\\meshcentral-data\\config.json"
        )
        if not config_path or not config_path.exists():
            config_path = self._resolve_path(
                "/mnt/c/MeshCentral/meshcentral-data/config.json"
            )
        if not config_path or not config_path.exists():
            return {"github_configured": False, "source": None}

        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except Exception:
            return {"github_configured": False, "source": str(config_path)}

        auth = data.get("authStrategies") or {}
        if not auth:
            domains = data.get("domains") or {}
            for entry in domains.values():
                if isinstance(entry, dict) and entry.get("authStrategies"):
                    auth = entry.get("authStrategies") or {}
                    break

        return {
            "github_configured": "github" in auth,
            "source": str(config_path),
        }

    def _check_dns(
        self, domain: str, tools: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        result = {"domain": domain, "resolved": False, "ip": None, "error": None}
        try:
            ip = socket.gethostbyname(domain)
            result.update({"resolved": True, "ip": ip})
        except Exception as exc:
            result["error"] = str(exc)
        return result

    def _resolve_path(self, raw: str) -> Optional[Path]:
        if not raw:
            return None
        if os.name == "nt":
            return Path(raw)
        if len(raw) > 2 and raw[1:3] == ":\\":
            drive = raw[0].lower()
            tail = raw[3:].replace("\\", "/")
            return Path(f"/mnt/{drive}/{tail}")
        return Path(raw)

    def _tool_catalog(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": "tailscale",
                "name": "Tailscale",
                "capabilities": ["mesh_vpn"],
                "paths": [
                    "C:\\Program Files\\Tailscale\\tailscale.exe",
                    "C:\\Program Files\\Tailscale\\ipn.exe",
                    "/usr/bin/tailscale",
                ],
            },
            {
                "id": "openssh",
                "name": "OpenSSH Server",
                "capabilities": ["remote_files"],
                "paths": [
                    "C:\\Windows\\System32\\OpenSSH\\sshd.exe",
                    "/usr/sbin/sshd",
                ],
            },
            {
                "id": "smb_server",
                "name": "SMB Server",
                "capabilities": ["remote_files"],
                "paths": [
                    "C:\\Windows\\System32\\drivers\\srv.sys",
                ],
            },
            {
                "id": "rustdesk_client",
                "name": "RustDesk Client",
                "capabilities": ["remote_desktop"],
                "paths": [
                    "C:\\Program Files\\RustDesk\\rustdesk.exe",
                    "C:\\Program Files\\RustDesk\\RustDesk.exe",
                ],
            },
            {
                "id": "rustdesk_server",
                "name": "RustDesk Server",
                "capabilities": ["remote_desktop"],
                "paths": [
                    "C:\\RustDeskServer\\hbbs.exe",
                    "C:\\RustDeskServer\\hbbr.exe",
                ],
            },
            {
                "id": "sunshine",
                "name": "Sunshine",
                "capabilities": ["remote_desktop"],
                "paths": [
                    "C:\\Program Files\\Sunshine\\sunshine.exe",
                ],
            },
            {
                "id": "meshcentral",
                "name": "MeshCentral",
                "capabilities": ["remote_desktop", "remote_web"],
                "paths": [
                    "C:\\MeshCentral\\meshcentral.exe",
                    "C:\\MeshCentral\\meshcentral-data\\config.json",
                ],
            },
            {
                "id": "nginx",
                "name": "Nginx",
                "capabilities": ["reverse_proxy"],
                "paths": [
                    "C:\\nginx\\nginx.exe",
                    "C:\\nginx\\conf\\nginx.conf",
                ],
            },
        ]
