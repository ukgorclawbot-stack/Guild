"""
Tests for Phase 5.6: RBAC Integration
"""

import pytest
from uaf.rbac import (
    RBACManager, Permission, Role, User,
    require_permission, require_any_permission
)
from uaf.audit_logging import AuditLogger


class TestRoles:
    """Test role management"""
    
    def test_create_role(self):
        """Test creating custom role"""
        manager = RBACManager()
        
        perms = [Permission.WORKFLOW_READ, Permission.WORKFLOW_EXECUTE]
        role = manager.create_role(
            "custom", "Custom role", perms, "admin"
        )
        
        assert role.name == "custom"
        assert Permission.WORKFLOW_READ in role.permissions
        assert Permission.WORKFLOW_EXECUTE in role.permissions
    
    def test_role_exists(self):
        """Test that default roles exist"""
        manager = RBACManager()
        
        assert "admin" in manager.roles
        assert "developer" in manager.roles
        assert "reviewer" in manager.roles
        assert "viewer" in manager.roles
    
    def test_admin_has_all_permissions(self):
        """Test admin role has all permissions"""
        manager = RBACManager()
        admin_role = manager.get_role("admin")
        
        assert len(admin_role.permissions) == len(Permission)
    
    def test_developer_has_workflow_permissions(self):
        """Test developer role has workflow permissions"""
        manager = RBACManager()
        dev_role = manager.get_role("developer")
        
        assert Permission.WORKFLOW_CREATE in dev_role.permissions
        assert Permission.WORKFLOW_EXECUTE in dev_role.permissions
        assert Permission.VERSION_PUBLISH in dev_role.permissions
    
    def test_update_role_permissions(self):
        """Test updating role permissions"""
        manager = RBACManager()
        
        new_perms = [Permission.WORKFLOW_READ, Permission.AUDIT_READ]
        role = manager.update_role_permissions(
            "viewer", new_perms, "admin"
        )
        
        assert Permission.WORKFLOW_READ in role.permissions
        assert Permission.AUDIT_READ in role.permissions
        assert len(role.permissions) == 2


class TestUsers:
    """Test user management"""
    
    def test_create_user(self):
        """Test creating user"""
        manager = RBACManager()
        
        user = manager.create_user(
            "user1", "Test User", ["developer"], "admin"
        )
        
        assert user.user_id == "user1"
        assert "developer" in user.roles
    
    def test_user_inherits_role_permissions(self):
        """Test user inherits permissions from role"""
        manager = RBACManager()
        
        user = manager.create_user(
            "user1", "Test User", ["developer"], "admin"
        )
        
        assert Permission.WORKFLOW_CREATE in user.permissions
        assert Permission.WORKFLOW_EXECUTE in user.permissions
    
    def test_user_multiple_roles(self):
        """Test user with multiple roles"""
        manager = RBACManager()
        
        user = manager.create_user(
            "user1", "Test User",
            ["developer", "reviewer"],
            "admin"
        )
        
        # Should have permissions from both roles
        assert Permission.WORKFLOW_CREATE in user.permissions
        assert Permission.APPROVAL_APPROVE in user.permissions
    
    def test_assign_role_to_user(self):
        """Test assigning role to existing user"""
        manager = RBACManager()
        
        user = manager.create_user(
            "user1", "Test User", ["viewer"], "admin"
        )
        
        manager.assign_role_to_user("user1", "developer", "admin")
        user = manager.get_user("user1")
        
        assert "developer" in user.roles
        assert Permission.WORKFLOW_CREATE in user.permissions
    
    def test_remove_role_from_user(self):
        """Test removing role from user"""
        manager = RBACManager()
        
        user = manager.create_user(
            "user1", "Test User",
            ["developer", "reviewer"],
            "admin"
        )
        
        manager.remove_role_from_user("user1", "reviewer", "admin")
        user = manager.get_user("user1")
        
        assert "reviewer" not in user.roles
        assert Permission.APPROVAL_APPROVE not in user.permissions


class TestPermissions:
    """Test permission checking"""
    
    def test_check_permission(self):
        """Test checking if user has permission"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["developer"], "admin")
        
        has_perm = manager.check_permission(
            "user1", Permission.WORKFLOW_CREATE
        )
        assert has_perm
    
    def test_check_permission_denied(self):
        """Test permission denial"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["viewer"], "admin")
        
        has_perm = manager.check_permission(
            "user1", Permission.WORKFLOW_CREATE
        )
        assert not has_perm
    
    def test_check_any_permission(self):
        """Test checking any permission"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["developer"], "admin")
        
        perms = [
            Permission.ROLE_CREATE,  # Not granted
            Permission.WORKFLOW_CREATE  # Granted
        ]
        has_any = manager.check_any_permission("user1", perms)
        assert has_any
    
    def test_check_all_permissions(self):
        """Test checking all permissions"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["developer"], "admin")
        
        perms = [
            Permission.WORKFLOW_CREATE,
            Permission.WORKFLOW_EXECUTE
        ]
        has_all = manager.check_all_permissions("user1", perms)
        assert has_all
    
    def test_check_all_permissions_denied(self):
        """Test all permissions check failure"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["viewer"], "admin")
        
        perms = [
            Permission.WORKFLOW_READ,  # Granted
            Permission.WORKFLOW_CREATE  # Not granted
        ]
        has_all = manager.check_all_permissions("user1", perms)
        assert not has_all


class TestPermissionDecorators:
    """Test permission decorators"""
    
    def test_require_permission_decorator(self):
        """Test require_permission decorator"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["developer"], "admin")
        
        class TestService:
            def __init__(self, rbac_mgr):
                self.rbac_manager = rbac_mgr
            
            @require_permission(Permission.WORKFLOW_CREATE)
            def create_workflow(self, user_id, name):
                return f"Created {name}"
        
        service = TestService(manager)
        result = service.create_workflow("user1", "test_wf")
        assert result == "Created test_wf"
    
    def test_require_permission_denied(self):
        """Test permission denied with decorator"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["viewer"], "admin")
        
        class TestService:
            def __init__(self, rbac_mgr):
                self.rbac_manager = rbac_mgr
            
            @require_permission(Permission.WORKFLOW_CREATE)
            def create_workflow(self, user_id, name):
                return f"Created {name}"
        
        service = TestService(manager)
        with pytest.raises(PermissionError):
            service.create_workflow("user1", "test_wf")
    
    def test_require_any_permission_decorator(self):
        """Test require_any_permission decorator"""
        manager = RBACManager()
        manager.create_user("user1", "Test", ["developer"], "admin")
        
        class TestService:
            def __init__(self, rbac_mgr):
                self.rbac_manager = rbac_mgr
            
            @require_any_permission(
                Permission.ROLE_CREATE,
                Permission.WORKFLOW_CREATE
            )
            def perform_action(self, user_id):
                return "Action performed"
        
        service = TestService(manager)
        result = service.perform_action("user1")
        assert result == "Action performed"


class TestAuditIntegration:
    """Test integration with audit logging"""
    
    def test_role_creation_logged(self):
        """Test role creation is logged"""
        audit = AuditLogger()
        manager = RBACManager(audit)
        
        manager.create_role(
            "custom", "Custom role",
            [Permission.WORKFLOW_READ],
            "admin"
        )
        
        events = audit.get_events()
        assert len(events) > 0
    
    def test_user_creation_logged(self):
        """Test user creation is logged"""
        audit = AuditLogger()
        manager = RBACManager(audit)
        
        manager.create_user("user1", "Test", ["viewer"], "admin")
        
        events = audit.get_events()
        assert any("user1" in str(e.resource_id) for e in events)
    
    def test_permission_check_logged(self):
        """Test permission checks are logged"""
        audit = AuditLogger()
        manager = RBACManager(audit)
        manager.create_user("user1", "Test", ["developer"], "admin")
        
        manager.check_permission("user1", Permission.WORKFLOW_CREATE)
        
        events = audit.get_events()
        assert len(events) > 0


class TestRBACStatistics:
    """Test RBAC statistics"""
    
    def test_get_statistics(self):
        """Test getting RBAC statistics"""
        manager = RBACManager()
        manager.create_user("user1", "Test1", ["developer"], "admin")
        manager.create_user("user2", "Test2", ["viewer"], "admin")
        
        stats = manager.get_statistics()
        
        assert stats["total_users"] == 2
        assert stats["active_users"] == 2
        assert stats["total_roles"] == 4  # admin, developer, reviewer, viewer
        assert stats["permissions_defined"] == len(Permission)


class TestIntegration:
    """Integration tests"""
    
    def test_complete_rbac_workflow(self):
        """Test complete RBAC workflow"""
        manager = RBACManager()
        
        # Create developer user
        dev = manager.create_user(
            "dev1", "Developer",
            ["developer"],
            "admin"
        )
        
        # Create reviewer user
        reviewer = manager.create_user(
            "rev1", "Reviewer",
            ["reviewer"],
            "admin"
        )
        
        # Verify permissions
        assert manager.check_permission(
            "dev1", Permission.WORKFLOW_CREATE
        )
        assert manager.check_permission(
            "rev1", Permission.APPROVAL_APPROVE
        )
        assert not manager.check_permission(
            "dev1", Permission.APPROVAL_APPROVE
        )
        
        # Promote developer to also be reviewer
        manager.assign_role_to_user("dev1", "reviewer", "admin")
        assert manager.check_permission(
            "dev1", Permission.APPROVAL_APPROVE
        )
        
        # Verify statistics
        stats = manager.get_statistics()
        assert stats["total_users"] == 2
        assert stats["active_users"] == 2
    
    def test_multi_role_permission_aggregation(self):
        """Test permission aggregation across multiple roles"""
        manager = RBACManager()
        
        user = manager.create_user(
            "user1", "MultiRole",
            ["developer", "reviewer"],
            "admin"
        )
        
        # Should have workflow and approval permissions
        dev_perms = [
            Permission.WORKFLOW_CREATE,
            Permission.WORKFLOW_EXECUTE,
            Permission.VERSION_PUBLISH
        ]
        rev_perms = [
            Permission.APPROVAL_APPROVE,
            Permission.APPROVAL_REJECT
        ]
        
        for perm in dev_perms:
            assert manager.check_permission("user1", perm)
        for perm in rev_perms:
            assert manager.check_permission("user1", perm)
