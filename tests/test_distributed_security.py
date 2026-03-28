"""
Tests for Distributed Autonomy Security Integration

Tests cover:
- RBAC and permissions
- API key management
- Request signing and verification
- Audit logging
- Security context operations
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from kernel.distributed.security import (
    APIKey,
    AuditLogEntry,
    AutonomyRole,
    AutonomyPermission,
    APIKeyStatus,
    RequestSigner,
    DistributedAutonomySecurityContext,
    ROLE_PERMISSIONS,
)
from kernel.distributed.api_security import (
    APISecurityDependencies,
    AuditLogMiddleware,
    create_request_signature,
)


class TestAutonomyRole:
    """Test AutonomyRole enum."""

    def test_role_values(self):
        """Test role enum values."""
        assert AutonomyRole.ADMIN.value == "autonomy_admin"
        assert AutonomyRole.OPERATOR.value == "autonomy_operator"
        assert AutonomyRole.VIEWER.value == "autonomy_viewer"
        assert AutonomyRole.SYSTEM.value == "autonomy_system"


class TestAutonomyPermission:
    """Test AutonomyPermission enum."""

    def test_permission_values(self):
        """Test permission enum values."""
        assert AutonomyPermission.VIEW_CLUSTERS.value == "autonomy:view_clusters"
        assert AutonomyPermission.ROUTE_INCIDENT.value == "autonomy:route_incident"
        assert AutonomyPermission.ADMIN.value == "autonomy:admin"


class TestRolePermissions:
    """Test role-permission mappings."""

    def test_admin_has_all_permissions(self):
        """Test that admin role has all permissions."""
        admin_perms = ROLE_PERMISSIONS[AutonomyRole.ADMIN]
        assert AutonomyPermission.ADMIN in admin_perms
        assert len(admin_perms) == 7

    def test_viewer_has_read_only_permissions(self):
        """Test that viewer role has only read permissions."""
        viewer_perms = ROLE_PERMISSIONS[AutonomyRole.VIEWER]
        assert AutonomyPermission.VIEW_CLUSTERS in viewer_perms
        assert AutonomyPermission.ROUTE_INCIDENT not in viewer_perms

    def test_operator_has_operational_permissions(self):
        """Test that operator role has operational permissions."""
        op_perms = ROLE_PERMISSIONS[AutonomyRole.OPERATOR]
        assert AutonomyPermission.VIEW_CLUSTERS in op_perms
        assert AutonomyPermission.ROUTE_INCIDENT in op_perms
        assert AutonomyPermission.ADMIN not in op_perms


class TestAPIKey:
    """Test APIKey class."""

    def test_create_api_key(self):
        """Test creating an API key."""
        key = APIKey(
            key_id="test-key",
            secret="test-secret",
            role=AutonomyRole.OPERATOR,
            created_at=datetime.utcnow(),
        )

        assert key.key_id == "test-key"
        assert key.role == AutonomyRole.OPERATOR
        assert key.status == APIKeyStatus.ACTIVE

    def test_api_key_is_valid(self):
        """Test valid API key."""
        key = APIKey(
            key_id="test-key",
            secret="test-secret",
            role=AutonomyRole.OPERATOR,
            created_at=datetime.utcnow(),
            status=APIKeyStatus.ACTIVE,
        )

        assert key.is_valid() is True

    def test_api_key_expired(self):
        """Test expired API key."""
        key = APIKey(
            key_id="test-key",
            secret="test-secret",
            role=AutonomyRole.OPERATOR,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() - timedelta(hours=1),
            status=APIKeyStatus.ACTIVE,
        )

        assert key.is_valid() is False

    def test_api_key_revoked(self):
        """Test revoked API key."""
        key = APIKey(
            key_id="test-key",
            secret="test-secret",
            role=AutonomyRole.OPERATOR,
            created_at=datetime.utcnow(),
            status=APIKeyStatus.REVOKED,
        )

        assert key.is_valid() is False

    def test_api_key_permissions(self):
        """Test getting key permissions."""
        key = APIKey(
            key_id="test-key",
            secret="test-secret",
            role=AutonomyRole.VIEWER,
            created_at=datetime.utcnow(),
        )

        perms = key.get_permissions()
        assert AutonomyPermission.VIEW_CLUSTERS in perms
        assert AutonomyPermission.ROUTE_INCIDENT not in perms

    def test_api_key_has_permission(self):
        """Test checking key permission."""
        key = APIKey(
            key_id="test-key",
            secret="test-secret",
            role=AutonomyRole.OPERATOR,
            created_at=datetime.utcnow(),
        )

        assert key.has_permission(AutonomyPermission.VIEW_CLUSTERS) is True
        assert key.has_permission(AutonomyPermission.ADMIN) is False


class TestRequestSigner:
    """Test RequestSigner class."""

    def test_generate_signature(self):
        """Test signature generation."""
        signature = RequestSigner.generate_signature(
            secret="test-secret",
            method="POST",
            path="/api/clusters",
            body='{"key": "value"}',
            timestamp="2026-03-28T00:00:00",
            nonce="test-nonce",
        )

        assert signature is not None
        assert len(signature) == 64  # SHA256 hex length

    def test_verify_valid_signature(self):
        """Test verifying valid signature."""
        secret = "test-secret"
        method = "POST"
        path = "/api/clusters"
        body = '{"key": "value"}'
        timestamp = "2026-03-28T00:00:00"
        nonce = "test-nonce"

        signature = RequestSigner.generate_signature(
            secret, method, path, body, timestamp, nonce
        )

        valid = RequestSigner.verify_signature(
            secret, method, path, body, timestamp, nonce, signature
        )

        assert valid is True

    def test_verify_invalid_signature(self):
        """Test verifying invalid signature."""
        valid = RequestSigner.verify_signature(
            secret="test-secret",
            method="POST",
            path="/api/clusters",
            body='{"key": "value"}',
            timestamp="2026-03-28T00:00:00",
            nonce="test-nonce",
            signature="invalid-signature",
        )

        assert valid is False

    def test_generate_nonce(self):
        """Test nonce generation."""
        nonce1 = RequestSigner.generate_nonce()
        nonce2 = RequestSigner.generate_nonce()

        assert nonce1 is not None
        assert nonce2 is not None
        assert nonce1 != nonce2

    def test_timestamp_validation_valid(self):
        """Test valid timestamp."""
        timestamp = datetime.utcnow().isoformat()
        valid = RequestSigner.is_timestamp_valid(timestamp)
        assert valid is True

    def test_timestamp_validation_expired(self):
        """Test expired timestamp."""
        old_time = (datetime.utcnow() - timedelta(hours=1)).isoformat()
        valid = RequestSigner.is_timestamp_valid(old_time)
        assert valid is False


class TestDistributedAutonomySecurityContext:
    """Test DistributedAutonomySecurityContext class."""

    def setup_method(self):
        """Setup test fixtures."""
        self.context = DistributedAutonomySecurityContext()

    def test_create_api_key(self):
        """Test creating API key."""
        key = self.context.create_api_key(
            role=AutonomyRole.OPERATOR, description="test key"
        )

        assert key is not None
        assert key.role == AutonomyRole.OPERATOR
        assert key.description == "test key"
        assert key.status == APIKeyStatus.ACTIVE

    def test_validate_valid_api_key(self):
        """Test validating valid API key."""
        key = self.context.create_api_key(AutonomyRole.VIEWER)

        valid = self.context.validate_api_key(key.key_id)
        assert valid is True

    def test_validate_invalid_api_key(self):
        """Test validating invalid API key."""
        valid = self.context.validate_api_key("nonexistent-key")
        assert valid is False

    def test_get_valid_api_key(self):
        """Test getting valid API key."""
        created = self.context.create_api_key(AutonomyRole.VIEWER)

        retrieved = self.context.get_api_key(created.key_id)
        assert retrieved is not None
        assert retrieved.key_id == created.key_id

    def test_get_invalid_api_key(self):
        """Test getting invalid API key."""
        retrieved = self.context.get_api_key("nonexistent")
        assert retrieved is None

    def test_revoke_api_key(self):
        """Test revoking API key."""
        key = self.context.create_api_key(AutonomyRole.OPERATOR)

        revoked = self.context.revoke_api_key(key.key_id)
        assert revoked is True

        valid = self.context.validate_api_key(key.key_id)
        assert valid is False

    def test_check_permission_granted(self):
        """Test checking granted permission."""
        key = self.context.create_api_key(AutonomyRole.OPERATOR)

        has_perm = self.context.check_permission(
            key.key_id, AutonomyPermission.VIEW_CLUSTERS
        )
        assert has_perm is True

    def test_check_permission_denied(self):
        """Test checking denied permission."""
        key = self.context.create_api_key(AutonomyRole.VIEWER)

        has_perm = self.context.check_permission(key.key_id, AutonomyPermission.ADMIN)
        assert has_perm is False

    def test_verify_request_signature(self):
        """Test verifying request signature."""
        key = self.context.create_api_key(AutonomyRole.OPERATOR)

        timestamp = datetime.utcnow().isoformat()
        nonce = RequestSigner.generate_nonce()
        signature = RequestSigner.generate_signature(
            key.secret, "POST", "/api/test", "", timestamp, nonce
        )

        valid = self.context.verify_request_signature(
            key.key_id, "POST", "/api/test", "", signature, timestamp, nonce
        )

        assert valid is True

    def test_verify_request_signature_invalid(self):
        """Test verifying invalid signature."""
        key = self.context.create_api_key(AutonomyRole.OPERATOR)

        timestamp = datetime.utcnow().isoformat()
        nonce = RequestSigner.generate_nonce()

        valid = self.context.verify_request_signature(
            key.key_id, "POST", "/api/test", "", "invalid-signature", timestamp, nonce
        )

        assert valid is False

    def test_nonce_replay_detection(self):
        """Test nonce replay detection."""
        key = self.context.create_api_key(AutonomyRole.OPERATOR)

        timestamp = datetime.utcnow().isoformat()
        nonce = RequestSigner.generate_nonce()
        signature = RequestSigner.generate_signature(
            key.secret, "POST", "/api/test", "", timestamp, nonce
        )

        # First request should succeed
        valid1 = self.context.verify_request_signature(
            key.key_id, "POST", "/api/test", "", signature, timestamp, nonce
        )
        assert valid1 is True

        # Second request with same nonce should fail
        valid2 = self.context.verify_request_signature(
            key.key_id, "POST", "/api/test", "", signature, timestamp, nonce
        )
        assert valid2 is False

    def test_log_access_success(self):
        """Test logging successful access."""
        key = self.context.create_api_key(AutonomyRole.OPERATOR)

        self.context.log_access(
            user_id=key.key_id,
            action="GET",
            resource="/clusters",
            method="GET",
            status_code=200,
            success=True,
        )

        log = self.context.get_audit_log()
        assert len(log) == 1
        assert log[0].success is True
        assert log[0].status_code == 200

    def test_log_access_failure(self):
        """Test logging failed access."""
        self.context.log_access(
            user_id="unknown-key",
            action="GET",
            resource="/clusters",
            method="GET",
            status_code=401,
            success=False,
            error="Invalid API key",
        )

        log = self.context.get_audit_log()
        assert len(log) == 1
        assert log[0].success is False
        assert log[0].error == "Invalid API key"

    def test_get_audit_log_with_filter(self):
        """Test getting audit log with user filter."""
        key1 = self.context.create_api_key(AutonomyRole.ADMIN)
        key2 = self.context.create_api_key(AutonomyRole.VIEWER)

        self.context.log_access(key1.key_id, "GET", "/clusters", "GET", 200, True)
        self.context.log_access(key2.key_id, "POST", "/incidents", "POST", 201, True)

        log_key1 = self.context.get_audit_log(user_id=key1.key_id)
        assert len(log_key1) == 1
        assert log_key1[0].user_id == key1.key_id

    def test_list_api_keys(self):
        """Test listing all API keys."""
        key1 = self.context.create_api_key(AutonomyRole.ADMIN)
        key2 = self.context.create_api_key(AutonomyRole.VIEWER)

        keys = self.context.list_api_keys()
        assert len(keys) == 2

    def test_get_api_key_stats(self):
        """Test getting API key statistics."""
        self.context.create_api_key(AutonomyRole.ADMIN)
        self.context.create_api_key(AutonomyRole.ADMIN)
        self.context.create_api_key(AutonomyRole.VIEWER)

        stats = self.context.get_api_key_stats()
        assert stats["total_keys"] == 3
        assert stats["active_keys"] == 3
        assert stats["by_role"]["autonomy_admin"] == 2
        assert stats["by_role"]["autonomy_viewer"] == 1


class TestRequestSignatureHelper:
    """Test request signature helper."""

    def test_create_request_signature(self):
        """Test creating request signature."""
        headers = create_request_signature(
            secret="test-secret",
            method="POST",
            path="/api/clusters",
            body='{"key": "value"}',
        )

        assert "X-Timestamp" in headers
        assert "X-Nonce" in headers
        assert "X-Signature" in headers
        assert headers["X-Signature"] is not None


class TestAuditLogEntry:
    """Test AuditLogEntry."""

    def test_create_audit_log_entry(self):
        """Test creating audit log entry."""
        entry = AuditLogEntry(
            timestamp=datetime.utcnow(),
            user_id="key-123",
            action="POST",
            resource="/incidents",
            method="POST",
            status_code=201,
            success=True,
            ip_address="192.168.1.1",
        )

        assert entry.user_id == "key-123"
        assert entry.success is True
        assert entry.status_code == 201


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
