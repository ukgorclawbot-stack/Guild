"""IPC Command Authentication - Secure command validation for gRPC/IPC."""

from dataclasses import dataclass, field
from typing import Dict, Optional, Any
from enum import Enum
import hashlib
import hmac
import time
import json
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class AuthenticationMethod(Enum):
    """IPC authentication methods."""

    HMAC_SHA256 = "hmac_sha256"
    API_KEY = "api_key"
    TOKEN_BEARER = "bearer_token"
    MUTUAL_TLS = "mutual_tls"


@dataclass
class CommandSignature:
    """Signature for authenticated command."""

    command_id: str
    timestamp: float
    signature: str  # HMAC or hash
    nonce: str = ""  # For replay attack prevention

    def is_expired(self, max_age_seconds: int = 300) -> bool:
        """Check if command signature is too old."""
        return (time.time() - self.timestamp) > max_age_seconds


@dataclass
class AuthContext:
    """Authentication context for a command."""

    agent_id: str
    method: AuthenticationMethod
    authenticated: bool = False
    permissions: list = field(default_factory=list)
    authenticated_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class CommandAuthenticator:
    """Authenticates IPC commands."""

    def __init__(self, shared_secrets: Dict[str, str]):
        """Initialize with agent secrets."""
        self.shared_secrets = shared_secrets
        self.seen_nonces: set = set()  # Prevent replay attacks
        self.nonce_expiry = 300  # seconds

    def generate_signature(self, agent_id: str, command_data: str) -> CommandSignature:
        """Generate HMAC-SHA256 signature for command."""
        secret = self.shared_secrets.get(agent_id, "")
        timestamp = time.time()
        nonce = hashlib.sha256(f"{agent_id}{timestamp}".encode()).hexdigest()[:16]

        # Sign: timestamp + command_data + nonce
        message = f"{timestamp}:{command_data}:{nonce}".encode()
        signature = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()

        return CommandSignature(
            command_id=command_data[:20],
            timestamp=timestamp,
            signature=signature,
            nonce=nonce,
        )

    def verify_signature(
        self, agent_id: str, command_data: str, sig: CommandSignature
    ) -> bool:
        """Verify command signature."""
        # Check expiry
        if sig.is_expired():
            return False

        # Check for replay
        if sig.nonce in self.seen_nonces:
            return False

        # Verify HMAC
        secret = self.shared_secrets.get(agent_id, "")
        message = f"{sig.timestamp}:{command_data}:{sig.nonce}".encode()
        expected_sig = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()

        if hmac.compare_digest(sig.signature, expected_sig):
            self.seen_nonces.add(sig.nonce)
            return True

        return False

    def authenticate_command(
        self, agent_id: str, command: Dict[str, Any], signature: CommandSignature
    ) -> AuthContext:
        """Authenticate a full command with all checks."""
        command_data = json.dumps(command, sort_keys=True)

        is_valid = self.verify_signature(agent_id, command_data, signature)

        return AuthContext(
            agent_id=agent_id,
            method=AuthenticationMethod.HMAC_SHA256,
            authenticated=is_valid,
            authenticated_at=time.time() if is_valid else None,
            metadata={"command_id": signature.command_id},
        )


class APIKeyAuthenticator:
    """Authenticates commands with API keys."""

    def __init__(self, valid_keys: Dict[str, list]):
        """Initialize with valid API keys and their permissions."""
        self.valid_keys = valid_keys  # {key: [permissions]}

    def authenticate(self, api_key: str) -> AuthContext:
        """Authenticate with API key."""
        authenticated = api_key in self.valid_keys

        return AuthContext(
            agent_id=f"api_key_{api_key[:8]}",
            method=AuthenticationMethod.API_KEY,
            authenticated=authenticated,
            permissions=self.valid_keys.get(api_key, []),
            authenticated_at=time.time() if authenticated else None,
        )


class CommandAuthorizationManager(LifecycleStateMixin):
    """Manages command authorization and permissions."""

    COMMAND_PERMISSIONS = {
        "execute": ["execute_plugins", "manage_system"],
        "query": ["query_state", "view_logs"],
        "update": ["update_config", "manage_system"],
        "delete": ["delete_data", "manage_system"],
        "admin": ["admin_all"],
    }

    def __init__(self) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        payload = (
            StatusPayloadBuilder(service_name="CommandAuthorizationManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("command_types", len(self.COMMAND_PERMISSIONS))
            .build()
        )
        payload["type"] = "CommandAuthorizationManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "permission_map_accessible": isinstance(self.COMMAND_PERMISSIONS, dict),
            "permission_map_non_empty": len(self.COMMAND_PERMISSIONS) > 0,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="CommandAuthorizationManager permission map ready",
            checks=checks,
        )

    def check_permission(self, context: AuthContext, command_type: str) -> bool:
        """Check if agent has permission for command."""
        if not context.authenticated:
            return False

        required_perms = self.COMMAND_PERMISSIONS.get(command_type, [])
        agent_perms = context.permissions

        # Check if agent has any required permission
        return any(perm in agent_perms for perm in required_perms)

    def authorize_command(self, context: AuthContext, command: Dict[str, Any]) -> bool:
        """Authorize a full command."""
        command_type = command.get("type", "query")
        return self.check_permission(context, command_type)
