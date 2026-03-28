"""
FastAPI Security Dependencies for Distributed Autonomy APIs

Provides FastAPI dependencies for:
- API key authentication
- Permission checking
- Request signing validation
- Audit logging
"""

from typing import Optional, Dict, Any
from datetime import datetime
import logging

try:
    from fastapi import HTTPException, Header, Depends, Request
except ImportError:
    HTTPException = None
    Header = None
    Depends = None
    Request = None

from .security import (
    DistributedAutonomySecurityContext,
    AutonomyPermission,
    RequestSigner,
)

logger = logging.getLogger(__name__)


class APISecurityDependencies:
    """
    FastAPI dependencies for distributed autonomy security.

    Usage:
        security = APISecurityDependencies(context)

        @app.get("/secure")
        async def secure_endpoint(
            auth=Depends(security.require_auth),
            permission=Depends(security.require_permission(PERMISSION))
        ):
            return {"message": "authorized"}
    """

    def __init__(self, security_context: DistributedAutonomySecurityContext):
        """
        Initialize security dependencies.

        Args:
            security_context: DistributedAutonomySecurityContext instance
        """
        self.context = security_context

    def require_auth(
        self,
        x_api_key: Optional[str] = Header(None),
        x_signature: Optional[str] = Header(None),
        x_timestamp: Optional[str] = Header(None),
        x_nonce: Optional[str] = Header(None),
    ) -> Dict[str, Any]:
        """
        Verify API key and signature.

        Args:
            x_api_key: API key from header
            x_signature: Request signature from header
            x_timestamp: Timestamp from header
            x_nonce: Nonce from header

        Returns:
            Dictionary with key_id and role

        Raises:
            HTTPException: If authentication fails
        """
        if HTTPException is None:
            raise ImportError("FastAPI is required for API security")

        # Validate API key presence
        if not x_api_key:
            raise HTTPException(
                status_code=401, detail="Missing API key (X-API-Key header)"
            )

        # Validate API key
        if not self.context.validate_api_key(x_api_key):
            raise HTTPException(status_code=401, detail="Invalid or expired API key")

        # If signature provided, validate it
        if x_signature and x_timestamp and x_nonce:
            valid = self.context.verify_request_signature(
                key_id=x_api_key,
                method="",  # Should be passed from request context
                path="",  # Should be passed from request context
                body="",  # Should be passed from request context
                signature=x_signature,
                timestamp=x_timestamp,
                nonce=x_nonce,
            )

            if not valid:
                raise HTTPException(status_code=401, detail="Invalid request signature")

        # Get key and return auth info
        key = self.context.get_api_key(x_api_key)
        if not key:
            raise HTTPException(status_code=401, detail="Could not retrieve API key")

        return {
            "key_id": x_api_key,
            "role": key.role,
            "permissions": key.get_permissions(),
        }

    def require_permission(self, permission: AutonomyPermission):
        """
        Create a dependency that checks for a specific permission.

        Args:
            permission: Permission to require

        Returns:
            Dependency function
        """

        async def check_permission(auth=Depends(self.require_auth)) -> Dict[str, Any]:
            """Check if authenticated user has permission."""
            if HTTPException is None:
                raise ImportError("FastAPI is required")

            key_id = auth.get("key_id")
            if not self.context.check_permission(key_id, permission):
                raise HTTPException(
                    status_code=403, detail=f"Permission denied: {permission.value}"
                )

            return auth

        return check_permission

    def require_admin(self):
        """Create dependency for admin role requirement."""
        from .security import AutonomyRole

        async def check_admin(auth=Depends(self.require_auth)) -> Dict[str, Any]:
            """Check if authenticated user is admin."""
            if HTTPException is None:
                raise ImportError("FastAPI is required")

            role = auth.get("role")
            if role != AutonomyRole.ADMIN:
                raise HTTPException(status_code=403, detail="Admin role required")

            return auth

        return check_admin


class AuditLogMiddleware:
    """
    Middleware for logging API access to audit log.

    Usage:
        security = DistributedAutonomySecurityContext()
        middleware = AuditLogMiddleware(security)
        app.middleware("http")(middleware.process)
    """

    def __init__(self, security_context: DistributedAutonomySecurityContext):
        """
        Initialize middleware.

        Args:
            security_context: DistributedAutonomySecurityContext instance
        """
        self.context = security_context

    async def process(self, request: Request, call_next):
        """
        Process request and log access.

        Args:
            request: FastAPI Request
            call_next: Next middleware/endpoint

        Returns:
            Response
        """
        if Request is None:
            # FastAPI not available, just pass through
            return await call_next(request)

        # Extract auth info
        api_key = request.headers.get("X-API-Key", "unknown")

        # Get client IP
        client_ip = None
        if request.client:
            client_ip = request.client.host

        # Get user agent
        user_agent = request.headers.get("user-agent")

        # Call endpoint
        try:
            response = await call_next(request)
            status_code = response.status_code
            success = 200 <= status_code < 400
        except Exception as e:
            status_code = 500
            success = False
            response = None
            raise
        finally:
            # Log access
            self.context.log_access(
                user_id=api_key,
                action=request.method,
                resource=request.url.path,
                method=request.method,
                status_code=status_code,
                success=success,
                ip_address=client_ip,
                user_agent=user_agent,
            )

        return response


def create_request_signature(
    secret: str, method: str, path: str, body: str = ""
) -> Dict[str, str]:
    """
    Create request signature for authenticated requests.

    Args:
        secret: API key secret
        method: HTTP method
        path: Request path
        body: Request body

    Returns:
        Dictionary with signature headers
    """
    timestamp = datetime.utcnow().isoformat()
    nonce = RequestSigner.generate_nonce()
    signature = RequestSigner.generate_signature(
        secret=secret,
        method=method,
        path=path,
        body=body,
        timestamp=timestamp,
        nonce=nonce,
    )

    return {
        "X-Timestamp": timestamp,
        "X-Nonce": nonce,
        "X-Signature": signature,
    }
