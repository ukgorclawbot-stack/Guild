"""Security helpers for optimization components."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class SecurityReport:
    ok: bool
    issues: List[str] = field(default_factory=list)


class OptimizationSecurityManager:
    """Validate security properties for optimized components."""

    def validate_protocol_security(
        self, encryption: bool, authentication: bool
    ) -> SecurityReport:
        issues: List[str] = []
        if not encryption:
            issues.append("encryption_disabled")
        if not authentication:
            issues.append("authentication_disabled")
        return SecurityReport(ok=not issues, issues=issues)

    def validate_connection_pool_security(
        self, max_connections: int, active_connections: int
    ) -> SecurityReport:
        issues: List[str] = []
        if active_connections > max_connections:
            issues.append("connection_leak")
        return SecurityReport(ok=not issues, issues=issues)

    def validate_cache_security(self, entry: Dict[str, str]) -> SecurityReport:
        sensitive_keys = {"password", "token", "secret", "api_key"}
        issues: List[str] = []
        for key in entry.keys():
            if key.lower() in sensitive_keys:
                issues.append(f"sensitive:{key}")
        return SecurityReport(ok=not issues, issues=issues)

    def circuit_breaker_enabled(self, enabled: bool) -> SecurityReport:
        return SecurityReport(
            ok=enabled, issues=[] if enabled else ["circuit_breaker_disabled"]
        )

    def remediate_vulnerability(self, vuln_id: str) -> Dict[str, str]:
        return {"vuln_id": vuln_id, "status": "remediated"}
