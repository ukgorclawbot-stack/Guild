"""
RBAC (Role-Based Access Control) System for UAF
Integrates with versioning, approvals, and audit logging
"""

from dataclasses import dataclass, field
from datetime import datetime, UTC
from enum import Enum
from typing import Dict, List, Set, Optional, Callable
from threading import RLock
import functools
from uaf.audit_logging import AuditLogger, AuditEventType


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Permission(Enum):
    """Standard permissions for UAF resources"""

    # Workflow permissions
    WORKFLOW_CREATE = "workflow:create"
    WORKFLOW_READ = "workflow:read"
    WORKFLOW_UPDATE = "workflow:update"
    WORKFLOW_DELETE = "workflow:delete"
    WORKFLOW_EXECUTE = "workflow:execute"

    # Version permissions
    VERSION_CREATE = "version:create"
    VERSION_PUBLISH = "version:publish"
    VERSION_ROLLBACK = "version:rollback"
    VERSION_DELETE = "version:delete"

    # Approval permissions
    APPROVAL_CREATE = "approval:create"
    APPROVAL_APPROVE = "approval:approve"
    APPROVAL_REJECT = "approval:reject"
    APPROVAL_ADMIN = "approval:admin"

    # User management
    USER_CREATE = "user:create"
    USER_READ = "user:read"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"

    # Role management
    ROLE_CREATE = "role:create"
    ROLE_UPDATE = "role:update"
    ROLE_DELETE = "role:delete"
    ROLE_ASSIGN = "role:assign"

    # Audit permissions
    AUDIT_READ = "audit:read"
    AUDIT_EXPORT = "audit:export"
    AUDIT_DELETE = "audit:delete"


@dataclass
class Role:
    """Role definition with permissions"""

    name: str
    description: str = ""
    permissions: Set[Permission] = field(default_factory=set)
    created_at: datetime = field(default_factory=_utc_now)
    created_by: str = ""

    def has_permission(self, permission: Permission) -> bool:
        """Check if role has specific permission"""
        return permission in self.permissions

    def add_permission(self, permission: Permission) -> None:
        """Add permission to role"""
        self.permissions.add(permission)

    def remove_permission(self, permission: Permission) -> None:
        """Remove permission from role"""
        self.permissions.discard(permission)


@dataclass
class User:
    """User with assigned roles"""

    user_id: str
    username: str
    roles: Set[str] = field(default_factory=set)
    permissions: Set[Permission] = field(default_factory=set)
    active: bool = True
    created_at: datetime = field(default_factory=_utc_now)
    created_by: str = ""
    metadata: Dict = field(default_factory=dict)

    def has_role(self, role_name: str) -> bool:
        """Check if user has specific role"""
        return role_name in self.roles

    def has_permission(self, permission: Permission) -> bool:
        """Check if user has specific permission"""
        return permission in self.permissions

    def has_any_permission(self, permissions: List[Permission]) -> bool:
        """Check if user has any of the permissions"""
        return any(p in self.permissions for p in permissions)

    def has_all_permissions(self, permissions: List[Permission]) -> bool:
        """Check if user has all permissions"""
        return all(p in self.permissions for p in permissions)


class RBACManager:
    """Manages roles, users, and permissions"""

    def __init__(self, audit_logger: Optional[AuditLogger] = None):
        """Initialize RBAC manager"""
        self.roles: Dict[str, Role] = {}
        self.users: Dict[str, User] = {}
        self.audit_logger = audit_logger or AuditLogger()
        self.lock = RLock()
        self._init_default_roles()

    def _init_default_roles(self) -> None:
        """Initialize default roles"""
        # Admin role - full permissions
        admin_role = Role("admin", "Administrator with full access")
        for perm in Permission:
            admin_role.add_permission(perm)
        self.roles["admin"] = admin_role

        # Developer role
        dev_role = Role("developer", "Developer with workflow permissions")
        dev_permissions = [
            Permission.WORKFLOW_CREATE,
            Permission.WORKFLOW_READ,
            Permission.WORKFLOW_UPDATE,
            Permission.WORKFLOW_EXECUTE,
            Permission.VERSION_CREATE,
            Permission.VERSION_PUBLISH,
            Permission.AUDIT_READ,
        ]
        for perm in dev_permissions:
            dev_role.add_permission(perm)
        self.roles["developer"] = dev_role

        # Reviewer role
        reviewer_role = Role("reviewer", "Reviewer with approval permissions")
        reviewer_permissions = [
            Permission.WORKFLOW_READ,
            Permission.VERSION_PUBLISH,
            Permission.APPROVAL_APPROVE,
            Permission.APPROVAL_REJECT,
            Permission.AUDIT_READ,
        ]
        for perm in reviewer_permissions:
            reviewer_role.add_permission(perm)
        self.roles["reviewer"] = reviewer_role

        # Viewer role
        viewer_role = Role("viewer", "Viewer with read-only access")
        viewer_permissions = [Permission.WORKFLOW_READ, Permission.AUDIT_READ]
        for perm in viewer_permissions:
            viewer_role.add_permission(perm)
        self.roles["viewer"] = viewer_role

    def create_role(
        self,
        name: str,
        description: str,
        permissions: List[Permission],
        created_by: str,
    ) -> Role:
        """Create new role"""
        with self.lock:
            if name in self.roles:
                raise ValueError(f"Role '{name}' already exists")

            role = Role(name, description)
            for perm in permissions:
                role.add_permission(perm)
            role.created_by = created_by

            self.roles[name] = role
            self.audit_logger.log_event(
                AuditEventType.ROLE_CREATED,
                created_by,
                name,
                "role",
                "create",
                "success",
                {"permissions": [p.value for p in permissions]},
            )
            return role

    def update_role_permissions(
        self, role_name: str, permissions: List[Permission], updated_by: str
    ) -> Role:
        """Update role permissions"""
        with self.lock:
            if role_name not in self.roles:
                raise ValueError(f"Role '{role_name}' not found")

            role = self.roles[role_name]
            old_perms = set(role.permissions)

            role.permissions.clear()
            for perm in permissions:
                role.add_permission(perm)

            self.audit_logger.log_event(
                AuditEventType.ROLE_UPDATED,
                updated_by,
                role_name,
                "role",
                "update",
                "success",
                {
                    "old_permissions": [p.value for p in old_perms],
                    "new_permissions": [p.value for p in permissions],
                },
            )
            return role

    def create_user(
        self, user_id: str, username: str, roles: List[str], created_by: str
    ) -> User:
        """Create new user"""
        with self.lock:
            if user_id in self.users:
                raise ValueError(f"User '{user_id}' already exists")

            # Validate roles exist
            for role_name in roles:
                if role_name not in self.roles:
                    raise ValueError(f"Role '{role_name}' does not exist")

            user = User(user_id, username)
            user.created_by = created_by

            # Add roles and aggregate permissions
            for role_name in roles:
                user.roles.add(role_name)
                role = self.roles[role_name]
                user.permissions.update(role.permissions)

            self.users[user_id] = user
            self.audit_logger.log_event(
                AuditEventType.USER_CREATED,
                created_by,
                user_id,
                "user",
                "create",
                "success",
                {"roles": roles},
            )
            return user

    def assign_role_to_user(
        self, user_id: str, role_name: str, assigned_by: str
    ) -> User:
        """Assign role to user"""
        with self.lock:
            if user_id not in self.users:
                raise ValueError(f"User '{user_id}' not found")
            if role_name not in self.roles:
                raise ValueError(f"Role '{role_name}' not found")

            user = self.users[user_id]
            if role_name in user.roles:
                return user  # Already assigned

            user.roles.add(role_name)
            role = self.roles[role_name]
            user.permissions.update(role.permissions)

            self.audit_logger.log_event(
                AuditEventType.ROLE_ASSIGNED,
                assigned_by,
                user_id,
                "user",
                "role_assign",
                "success",
                {"role": role_name},
            )
            return user

    def remove_role_from_user(
        self, user_id: str, role_name: str, removed_by: str
    ) -> User:
        """Remove role from user"""
        with self.lock:
            if user_id not in self.users:
                raise ValueError(f"User '{user_id}' not found")

            user = self.users[user_id]
            if role_name not in user.roles:
                return user  # Not assigned

            user.roles.discard(role_name)

            # Recalculate permissions from remaining roles
            user.permissions.clear()
            for r_name in user.roles:
                role = self.roles[r_name]
                user.permissions.update(role.permissions)

            self.audit_logger.log_event(
                AuditEventType.ROLE_REMOVED,
                removed_by,
                user_id,
                "user",
                "role_remove",
                "success",
                {"role": role_name},
            )
            return user

    def check_permission(self, user_id: str, permission: Permission) -> bool:
        """Check if user has permission"""
        if user_id not in self.users:
            self.audit_logger.log_permission_check(
                user_id, "unknown", "resource", False
            )
            return False

        user = self.users[user_id]
        has_perm = user.has_permission(permission)

        self.audit_logger.log_permission_check(
            user_id, permission.value, "resource", has_perm
        )
        return has_perm

    def check_any_permission(self, user_id: str, permissions: List[Permission]) -> bool:
        """Check if user has any of the permissions"""
        if user_id not in self.users:
            return False

        user = self.users[user_id]
        return user.has_any_permission(permissions)

    def check_all_permissions(
        self, user_id: str, permissions: List[Permission]
    ) -> bool:
        """Check if user has all permissions"""
        if user_id not in self.users:
            return False

        user = self.users[user_id]
        return user.has_all_permissions(permissions)

    def get_user(self, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return self.users.get(user_id)

    def get_role(self, role_name: str) -> Optional[Role]:
        """Get role by name"""
        return self.roles.get(role_name)

    def get_user_permissions(self, user_id: str) -> Set[Permission]:
        """Get all permissions for user"""
        user = self.users.get(user_id)
        return user.permissions if user else set()

    def list_users(self) -> List[User]:
        """List all users"""
        return list(self.users.values())

    def list_roles(self) -> List[Role]:
        """List all roles"""
        return list(self.roles.values())

    def get_statistics(self) -> Dict:
        """Get RBAC statistics"""
        active_users = sum(1 for u in self.users.values() if u.active)
        return {
            "total_users": len(self.users),
            "active_users": active_users,
            "total_roles": len(self.roles),
            "permissions_defined": len(Permission),
        }


def require_permission(*permissions: Permission):
    """Decorator to enforce permission checks"""

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(self, user_id: str, *args, **kwargs):
            rbac_manager = getattr(self, "rbac_manager", None)
            if not rbac_manager:
                raise RuntimeError("rbac_manager not found in class instance")

            # Check all required permissions
            if not rbac_manager.check_all_permissions(user_id, list(permissions)):
                raise PermissionError(
                    f"User {user_id} lacks required permissions: "
                    f"{[p.value for p in permissions]}"
                )

            return func(self, user_id, *args, **kwargs)

        return wrapper

    return decorator


def require_any_permission(*permissions: Permission):
    """Decorator to enforce any permission check"""

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(self, user_id: str, *args, **kwargs):
            rbac_manager = getattr(self, "rbac_manager", None)
            if not rbac_manager:
                raise RuntimeError("rbac_manager not found in class instance")

            # Check any required permission
            if not rbac_manager.check_any_permission(user_id, list(permissions)):
                raise PermissionError(
                    f"User {user_id} lacks any of required permissions: "
                    f"{[p.value for p in permissions]}"
                )

            return func(self, user_id, *args, **kwargs)

        return wrapper

    return decorator
