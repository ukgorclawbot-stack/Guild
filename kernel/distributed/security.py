"""
Security Integration for Distributed Autonomy APIs

Provides:
- Role-based access control (RBAC) for autonomy operations
- API key authentication and management
- Request signing with HMAC-SHA256
- Audit logging for all API access
- Integration with existing security_hardening module
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum
from datetime import datetime, timedelta
import logging
import hashlib
import hmac
import secrets

logger = logging.getLogger(__name__)


class AutonomyRole(str, Enum):
    """Roles for distributed autonomy operations."""

    ADMIN = "autonomy_admin"
    OPERATOR = "autonomy_operator"
    VIEWER = "autonomy_viewer"
    SYSTEM = "autonomy_system"


class AutonomyPermission(str, Enum):
    """Fine-grained permissions for autonomy operations."""

    VIEW_CLUSTERS = "autonomy:view_clusters"
    VIEW_INCIDENTS = "autonomy:view_incidents"
    ROUTE_INCIDENT = "autonomy:route_incident"
    MANAGE_POLICY = "autonomy:manage_policy"
    VIEW_METRICS = "autonomy:view_metrics"
    VIEW_LEADER = "autonomy:view_leader"
    ADMIN = "autonomy:admin"


class APIKeyStatus(str, Enum):
    """Status of an API key."""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


# ============================================================================
# Role-Based Access Control
# ============================================================================

ROLE_PERMISSIONS: Dict[AutonomyRole, List[AutonomyPermission]] = {
    AutonomyRole.ADMIN: [
        AutonomyPermission.VIEW_CLUSTERS,
        AutonomyPermission.VIEW_INCIDENTS,
        AutonomyPermission.ROUTE_INCIDENT,
        AutonomyPermission.MANAGE_POLICY,
        AutonomyPermission.VIEW_METRICS,
        AutonomyPermission.VIEW_LEADER,
        AutonomyPermission.ADMIN,
    ],
    AutonomyRole.OPERATOR: [
        AutonomyPermission.VIEW_CLUSTERS,
        AutonomyPermission.VIEW_INCIDENTS,
        AutonomyPermission.ROUTE_INCIDENT,
        AutonomyPermission.MANAGE_POLICY,
        AutonomyPermission.VIEW_METRICS,
        AutonomyPermission.VIEW_LEADER,
    ],
    AutonomyRole.VIEWER: [
        AutonomyPermission.VIEW_CLUSTERS,
        AutonomyPermission.VIEW_INCIDENTS,
        AutonomyPermission.VIEW_METRICS,
        AutonomyPermission.VIEW_LEADER,
    ],
    AutonomyRole.SYSTEM: [
        AutonomyPermission.VIEW_CLUSTERS,
        AutonomyPermission.ROUTE_INCIDENT,
        AutonomyPermission.VIEW_METRICS,
    ],
}


# ============================================================================
# API Key Management
# ============================================================================


@dataclass
class APIKey:
    """Represents an API key for authentication."""

    key_id: str
    secret: str
    role: AutonomyRole
    created_at: datetime
    expires_at: Optional[datetime] = None
    status: APIKeyStatus = APIKeyStatus.ACTIVE
    description: Optional[str] = None
    last_used: Optional[datetime] = None

    def is_valid(self) -> bool:
        """Check if API key is valid and not expired."""
        if self.status != APIKeyStatus.ACTIVE:
            return False

        if self.expires_at and datetime.utcnow() > self.expires_at:
            return False

        return True

    def get_permissions(self) -> List[AutonomyPermission]:
        """Get permissions for this key's role."""
        return ROLE_PERMISSIONS.get(self.role, [])

    def has_permission(self, permission: AutonomyPermission) -> bool:
        """Check if key has a specific permission."""
        return permission in self.get_permissions()

    def update_last_used(self) -> None:
        """Update last used timestamp."""
        self.last_used = datetime.utcnow()


@dataclass
class AuditLogEntry:
    """Audit log entry for API access."""

    timestamp: datetime
    user_id: str
    action: str
    resource: str
    method: str
    status_code: int
    success: bool
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# ============================================================================
# Request Signing
# ============================================================================


class RequestSigner:
    """Handles request signing and verification using HMAC-SHA256."""

    ALGORITHM = "sha256"
    HEADER_SIGNATURE = "X-Signature"
    HEADER_TIMESTAMP = "X-Timestamp"
    HEADER_NONCE = "X-Nonce"

    @staticmethod
    def generate_signature(
        secret: str, method: str, path: str, body: str, timestamp: str, nonce: str
    ) -> str:
        """
        Generate HMAC-SHA256 signature for request.

        Args:
            secret: API key secret
            method: HTTP method (GET, POST, etc.)
            path: Request path
            body: Request body
            timestamp: Timestamp string
            nonce: Unique nonce value

        Returns:
            Signature hex string
        """
        # Signature data: METHOD + PATH + BODY + TIMESTAMP + NONCE
        data = f"{method}|{path}|{body}|{timestamp}|{nonce}"
        signature = hmac.new(secret.encode(), data.encode(), hashlib.sha256).hexdigest()
        return signature

    @staticmethod
    def verify_signature(
        secret: str,
        method: str,
        path: str,
        body: str,
        timestamp: str,
        nonce: str,
        signature: str,
    ) -> bool:
        """
        Verify request signature.

        Args:
            secret: API key secret
            method: HTTP method
            path: Request path
            body: Request body
            timestamp: Timestamp string
            nonce: Nonce from header
            signature: Signature to verify

        Returns:
            True if signature is valid
        """
        expected = RequestSigner.generate_signature(
            secret, method, path, body, timestamp, nonce
        )
        return hmac.compare_digest(signature, expected)

    @staticmethod
    def generate_nonce() -> str:
        """Generate a unique nonce value."""
        return secrets.token_hex(16)

    @staticmethod
    def is_timestamp_valid(timestamp_str: str, max_age_seconds: int = 300) -> bool:
        """
        Check if timestamp is within acceptable age.

        Args:
            timestamp_str: ISO format timestamp
            max_age_seconds: Maximum age in seconds (default 5 minutes)

        Returns:
            True if timestamp is recent enough
        """
        try:
            timestamp = datetime.fromisoformat(timestamp_str)
            age = datetime.utcnow() - timestamp
            return age.total_seconds() <= max_age_seconds
        except (ValueError, TypeError):
            return False


# ============================================================================
# Security Context
# ============================================================================


class DistributedAutonomySecurityContext:
    """
    Security context for distributed autonomy operations.

    Manages:
    - API key validation
    - Role-based access control
    - Request signing
    - Audit logging
    """

    def __init__(self, max_key_age_days: int = 365):
        """
        Initialize security context.

        Args:
            max_key_age_days: Maximum age for API keys in days
        """
        self.max_key_age_days = max_key_age_days
        self._api_keys: Dict[str, APIKey] = {}
        self._audit_log: List[AuditLogEntry] = []
        self._used_nonces: Dict[str, datetime] = {}
        self._nonce_ttl = timedelta(minutes=5)

    def create_api_key(
        self,
        role: AutonomyRole,
        description: Optional[str] = None,
        expires_in_days: Optional[int] = None,
    ) -> APIKey:
        """
        Create a new API key.

        Args:
            role: Role for the key
            description: Optional description
            expires_in_days: Optional expiration time

        Returns:
            New APIKey
        """
        key_id = f"key_{secrets.token_hex(8)}"
        secret = secrets.token_hex(32)

        expires_at = None
        if expires_in_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_in_days)
        elif self.max_key_age_days:
            expires_at = datetime.utcnow() + timedelta(days=self.max_key_age_days)

        key = APIKey(
            key_id=key_id,
            secret=secret,
            role=role,
            created_at=datetime.utcnow(),
            expires_at=expires_at,
            description=description,
        )

        self._api_keys[key_id] = key
        logger.info(f"Created API key {key_id} with role {role}")

        return key

    def validate_api_key(self, key_id: str) -> bool:
        """
        Validate an API key.

        Args:
            key_id: Key ID to validate

        Returns:
            True if key is valid
        """
        key = self._api_keys.get(key_id)
        if not key:
            return False

        is_valid = key.is_valid()

        if is_valid:
            key.update_last_used()

        return is_valid

    def get_api_key(self, key_id: str) -> Optional[APIKey]:
        """
        Get API key if valid.

        Args:
            key_id: Key ID

        Returns:
            APIKey if valid, None otherwise
        """
        if self.validate_api_key(key_id):
            return self._api_keys.get(key_id)
        return None

    def revoke_api_key(self, key_id: str) -> bool:
        """
        Revoke an API key.

        Args:
            key_id: Key ID to revoke

        Returns:
            True if revoked successfully
        """
        key = self._api_keys.get(key_id)
        if key:
            key.status = APIKeyStatus.REVOKED
            logger.info(f"Revoked API key {key_id}")
            return True
        return False

    def check_permission(self, key_id: str, permission: AutonomyPermission) -> bool:
        """
        Check if API key has permission.

        Args:
            key_id: API key ID
            permission: Permission to check

        Returns:
            True if key has permission
        """
        key = self.get_api_key(key_id)
        if not key:
            return False

        return key.has_permission(permission)

    def verify_request_signature(
        self,
        key_id: str,
        method: str,
        path: str,
        body: str,
        signature: str,
        timestamp: str,
        nonce: str,
    ) -> bool:
        """
        Verify request signature.

        Args:
            key_id: API key ID
            method: HTTP method
            path: Request path
            body: Request body (empty string if none)
            signature: Signature from header
            timestamp: Timestamp from header
            nonce: Nonce from header

        Returns:
            True if signature is valid
        """
        # Check timestamp
        if not RequestSigner.is_timestamp_valid(timestamp):
            logger.warning(f"Invalid timestamp: {timestamp}")
            return False

        # Check nonce
        if self._is_nonce_used(nonce):
            logger.warning(f"Nonce replay detected: {nonce}")
            return False

        # Get key
        key = self.get_api_key(key_id)
        if not key:
            logger.warning(f"Invalid key ID: {key_id}")
            return False

        # Verify signature
        valid = RequestSigner.verify_signature(
            key.secret, method, path, body, timestamp, nonce, signature
        )

        if valid:
            self._record_nonce(nonce)

        return valid

    def log_access(
        self,
        user_id: str,
        action: str,
        resource: str,
        method: str,
        status_code: int,
        success: bool,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> None:
        """
        Log an API access.

        Args:
            user_id: User/key ID
            action: Action performed
            resource: Resource accessed
            method: HTTP method
            status_code: Response status code
            success: Whether action succeeded
            ip_address: Client IP address
            user_agent: Client user agent
            details: Additional details
            error: Error message if failed
        """
        entry = AuditLogEntry(
            timestamp=datetime.utcnow(),
            user_id=user_id,
            action=action,
            resource=resource,
            method=method,
            status_code=status_code,
            success=success,
            ip_address=ip_address,
            user_agent=user_agent,
            details=details,
            error=error,
        )

        self._audit_log.append(entry)

        log_level = logging.INFO if success else logging.WARNING
        logger.log(
            log_level, f"Access: {user_id} {method} {resource} {status_code} {success}"
        )

    def get_audit_log(
        self, limit: int = 100, user_id: Optional[str] = None
    ) -> List[AuditLogEntry]:
        """
        Get audit log entries.

        Args:
            limit: Maximum entries to return
            user_id: Optional filter by user ID

        Returns:
            List of audit log entries
        """
        entries = self._audit_log

        if user_id:
            entries = [e for e in entries if e.user_id == user_id]

        # Return most recent first
        return sorted(entries, key=lambda e: e.timestamp, reverse=True)[:limit]

    def _is_nonce_used(self, nonce: str) -> bool:
        """Check if nonce has been used recently."""
        if nonce in self._used_nonces:
            # Check if expired
            age = datetime.utcnow() - self._used_nonces[nonce]
            if age < self._nonce_ttl:
                return True
            else:
                del self._used_nonces[nonce]
        return False

    def _record_nonce(self, nonce: str) -> None:
        """Record a used nonce."""
        self._used_nonces[nonce] = datetime.utcnow()

    def list_api_keys(self) -> List[APIKey]:
        """Get all API keys."""
        return list(self._api_keys.values())

    def get_api_key_stats(self) -> Dict[str, Any]:
        """Get statistics about API keys."""
        keys = list(self._api_keys.values())
        active_keys = [k for k in keys if k.is_valid()]

        return {
            "total_keys": len(keys),
            "active_keys": len(active_keys),
            "expired_keys": len([k for k in keys if k.status == APIKeyStatus.EXPIRED]),
            "revoked_keys": len([k for k in keys if k.status == APIKeyStatus.REVOKED]),
            "by_role": {
                role.value: len([k for k in keys if k.role == role])
                for role in AutonomyRole
            },
        }
