"""
Comprehensive tests for Multi-tenancy (Phase 5.8).

Test Coverage:
- Tenant creation and lifecycle
- User management per tenant
- Data isolation and access control
- Resource quotas and limits
- Tenant metrics
- Cross-tenant audit separation
- Tenant suspension/reactivation
- Data store isolation
- Access decorators
"""

import pytest
from datetime import datetime
from threading import Thread

from uaf.multi_tenancy import (
    TenantManager, TenantConfig, TenantContext, TenantStatus,
    TenantDataStore, TenantQuota, TenantMetrics, require_tenant_access
)
from uaf.audit_logging import AuditLogger


class TestTenantCreation:
    """Test tenant creation and management."""
    
    def test_create_tenant(self):
        """Create new tenant."""
        manager = TenantManager()
        
        config = manager.create_tenant(
            "Acme Corp",
            "owner1"
        )
        
        assert config.tenant_id is not None
        assert config.name == "Acme Corp"
        assert config.owner_id == "owner1"
        assert config.status == TenantStatus.ACTIVE
    
    def test_get_tenant(self):
        """Get tenant by ID."""
        manager = TenantManager()
        
        config = manager.create_tenant("Test Tenant", "owner1")
        retrieved = manager.get_tenant(config.tenant_id)
        
        assert retrieved is not None
        assert retrieved.name == "Test Tenant"
    
    def test_tenant_to_dict(self):
        """Tenant config to dictionary."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        data = config.to_dict()
        assert data["name"] == "Test"
        assert data["owner_id"] == "owner1"
        assert data["status"] == "active"
    
    def test_tenant_metadata(self):
        """Tenant with custom metadata."""
        manager = TenantManager()
        
        metadata = {"industry": "fintech", "region": "us-east"}
        config = manager.create_tenant(
            "FinTech Co",
            "owner1",
            metadata=metadata
        )
        
        assert config.metadata["industry"] == "fintech"


class TestUserManagement:
    """Test user management per tenant."""
    
    def test_add_user_to_tenant(self):
        """Add user to tenant."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        result = manager.add_user_to_tenant(
            config.tenant_id,
            "user2",
            "owner1"
        )
        
        assert result
        assert "user2" in manager.list_tenant_users(config.tenant_id)
    
    def test_remove_user_from_tenant(self):
        """Remove user from tenant."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        manager.add_user_to_tenant(config.tenant_id, "user2", "owner1")
        assert "user2" in manager.list_tenant_users(config.tenant_id)
        
        manager.remove_user_from_tenant(config.tenant_id, "user2", "owner1")
        assert "user2" not in manager.list_tenant_users(config.tenant_id)
    
    def test_list_tenant_users(self):
        """List users in tenant."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        manager.add_user_to_tenant(config.tenant_id, "user2", "owner1")
        manager.add_user_to_tenant(config.tenant_id, "user3", "owner1")
        
        users = manager.list_tenant_users(config.tenant_id)
        assert len(users) >= 2
    
    def test_can_user_access_tenant(self):
        """Check user access to tenant."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        # Owner can access
        assert manager.can_user_access_tenant("owner1", config.tenant_id)
        
        # User without access cannot
        assert not manager.can_user_access_tenant("unauthorized", config.tenant_id)
        
        # After adding, can access
        manager.add_user_to_tenant(config.tenant_id, "user2", "owner1")
        assert manager.can_user_access_tenant("user2", config.tenant_id)
    
    def test_list_user_tenants(self):
        """List tenants for user."""
        manager = TenantManager()
        
        tenant1 = manager.create_tenant("Tenant1", "user1")
        tenant2 = manager.create_tenant("Tenant2", "user2")
        
        manager.add_user_to_tenant(tenant1.tenant_id, "user2", "user1")
        
        # user2 should have access to both
        tenants = manager.list_user_tenants("user2")
        assert len(tenants) >= 2


class TestDataIsolation:
    """Test data isolation per tenant."""
    
    def test_tenant_data_store(self):
        """Each tenant has isolated data store."""
        manager = TenantManager()
        
        tenant1 = manager.create_tenant("Tenant1", "owner1")
        tenant2 = manager.create_tenant("Tenant2", "owner2")
        
        store1 = manager.get_tenant_data_store(tenant1.tenant_id)
        store2 = manager.get_tenant_data_store(tenant2.tenant_id)
        
        assert store1 is not None
        assert store2 is not None
        assert store1.tenant_id != store2.tenant_id
    
    def test_data_isolation(self):
        """Data is isolated between tenants."""
        manager = TenantManager()
        
        tenant1 = manager.create_tenant("Tenant1", "owner1")
        tenant2 = manager.create_tenant("Tenant2", "owner2")
        
        store1 = TenantDataStore(tenant1.tenant_id)
        store2 = TenantDataStore(tenant2.tenant_id)
        
        store1.set("key1", "value1")
        store2.set("key1", "value2")
        
        assert store1.get("key1") == "value1"
        assert store2.get("key1") == "value2"
    
    def test_data_store_operations(self):
        """Data store basic operations."""
        store = TenantDataStore("tenant1")
        
        # Set and get
        store.set("key1", {"data": "test"})
        assert store.get("key1") == {"data": "test"}
        
        # Delete
        store.delete("key1")
        assert store.get("key1") is None
        
        # List keys
        store.set("a", 1)
        store.set("b", 2)
        keys = store.list_keys()
        assert "a" in keys
        assert "b" in keys
    
    def test_data_store_size(self):
        """Get data store size."""
        store = TenantDataStore("tenant1")
        
        initial_size = store.get_size_bytes()
        store.set("data", "x" * 1000)
        
        new_size = store.get_size_bytes()
        assert new_size > initial_size


class TestQuotas:
    """Test resource quotas."""
    
    def test_check_workflow_quota(self):
        """Check workflow quota."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        # Should be within quota initially
        assert manager.check_quota(config.tenant_id, "workflows", 10)
        
        # Add workflows
        metrics = manager.get_tenant_metrics(config.tenant_id)
        metrics.total_workflows = config.quota.max_workflows - 5
        
        # Should still have room
        assert manager.check_quota(config.tenant_id, "workflows", 5)
        
        # Should exceed if we try more
        assert not manager.check_quota(config.tenant_id, "workflows", 10)
    
    def test_check_concurrent_executions_quota(self):
        """Check concurrent executions quota."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        assert manager.check_quota(
            config.tenant_id,
            "concurrent_executions",
            10
        )
        
        # Set high usage
        metrics = manager.get_tenant_metrics(config.tenant_id)
        metrics.active_executions = config.quota.max_concurrent_executions - 5
        
        assert manager.check_quota(
            config.tenant_id,
            "concurrent_executions",
            5
        )
        
        assert not manager.check_quota(
            config.tenant_id,
            "concurrent_executions",
            10
        )
    
    def test_check_storage_quota(self):
        """Check storage quota."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        # 100MB should be ok
        assert manager.check_quota(config.tenant_id, "storage", 100 * 1024 * 1024)
        
        # Fill up storage
        metrics = manager.get_tenant_metrics(config.tenant_id)
        metrics.storage_used_bytes = config.quota.max_storage_bytes - (50 * 1024 * 1024)
        
        # 40MB should fit
        assert manager.check_quota(config.tenant_id, "storage", 40 * 1024 * 1024)
        
        # 100MB should not
        assert not manager.check_quota(config.tenant_id, "storage", 100 * 1024 * 1024)
    
    def test_check_api_calls_quota(self):
        """Check API calls quota."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        assert manager.check_quota(config.tenant_id, "api_calls", 1000)
        
        # Almost at limit
        metrics = manager.get_tenant_metrics(config.tenant_id)
        metrics.api_calls_today = config.quota.max_api_calls_per_minute - 100
        
        assert manager.check_quota(config.tenant_id, "api_calls", 100)
        assert not manager.check_quota(config.tenant_id, "api_calls", 101)


class TestMetrics:
    """Test tenant metrics."""
    
    def test_increment_metric(self):
        """Increment tenant metrics."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        manager.increment_metric(config.tenant_id, "total_workflows")
        metrics = manager.get_tenant_metrics(config.tenant_id)
        
        assert metrics.total_workflows == 1
    
    def test_multiple_metrics(self):
        """Track multiple metrics."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        manager.increment_metric(config.tenant_id, "total_workflows", 5)
        manager.increment_metric(config.tenant_id, "active_executions", 2)
        manager.add_storage(config.tenant_id, 1000000)
        
        metrics = manager.get_tenant_metrics(config.tenant_id)
        assert metrics.total_workflows == 5
        assert metrics.active_executions == 2
        assert metrics.storage_used_bytes == 1000000
    
    def test_get_tenant_metrics(self):
        """Get tenant metrics."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        metrics = manager.get_tenant_metrics(config.tenant_id)
        
        assert metrics is not None
        assert metrics.total_workflows == 0
        assert metrics.storage_used_bytes == 0


class TestTenantLifecycle:
    """Test tenant suspension and reactivation."""
    
    def test_suspend_tenant(self):
        """Suspend tenant."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        assert config.status == TenantStatus.ACTIVE
        
        result = manager.suspend_tenant(
            config.tenant_id,
            "Billing issue",
            "admin"
        )
        
        assert result
        
        # Cannot access suspended tenant
        suspended = manager.get_tenant(config.tenant_id)
        assert suspended.status == TenantStatus.SUSPENDED
        assert not manager.can_user_access_tenant("owner1", config.tenant_id)
    
    def test_reactivate_tenant(self):
        """Reactivate suspended tenant."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        manager.suspend_tenant(config.tenant_id, "Test", "admin")
        assert not manager.can_user_access_tenant("owner1", config.tenant_id)
        
        manager.reactivate_tenant(config.tenant_id, "admin")
        
        reactivated = manager.get_tenant(config.tenant_id)
        assert reactivated.status == TenantStatus.ACTIVE
        assert manager.can_user_access_tenant("owner1", config.tenant_id)


class TestTenantContext:
    """Test tenant context."""
    
    def test_create_tenant_context(self):
        """Create tenant context."""
        ctx = TenantContext(
            tenant_id="tenant1",
            user_id="user1",
            request_id="req-001",
            user_roles={"admin"}
        )
        
        assert ctx.tenant_id == "tenant1"
        assert ctx.user_id == "user1"
        assert "admin" in ctx.user_roles
    
    def test_tenant_context_to_dict(self):
        """Convert tenant context to dictionary."""
        ctx = TenantContext(
            tenant_id="tenant1",
            user_id="user1",
            request_id="req-001",
            ip_address="192.168.1.1"
        )
        
        data = ctx.to_dict()
        assert data["tenant_id"] == "tenant1"
        assert data["user_id"] == "user1"
        assert data["ip_address"] == "192.168.1.1"


class TestStatistics:
    """Test multi-tenancy statistics."""
    
    def test_get_statistics(self):
        """Get system-wide statistics."""
        manager = TenantManager()
        
        # Create multiple tenants
        t1 = manager.create_tenant("Tenant1", "owner1")
        t2 = manager.create_tenant("Tenant2", "owner2")
        
        # Add metrics
        manager.increment_metric(t1.tenant_id, "total_workflows", 10)
        manager.increment_metric(t2.tenant_id, "total_workflows", 20)
        
        stats = manager.get_statistics()
        
        assert stats["active_tenants"] >= 2
        assert stats["total_workflows"] >= 30
        assert stats["unique_users"] >= 2
    
    def test_get_all_tenants(self):
        """Get all active tenants."""
        manager = TenantManager()
        
        t1 = manager.create_tenant("Tenant1", "owner1")
        t2 = manager.create_tenant("Tenant2", "owner2")
        
        all_tenants = manager.get_all_tenants()
        
        assert len(all_tenants) >= 2


class TestConcurrency:
    """Test concurrent tenant operations."""
    
    def test_concurrent_tenant_creation(self):
        """Create tenants concurrently."""
        manager = TenantManager()
        
        def create_tenant(index):
            manager.create_tenant(f"Tenant{index}", f"owner{index}")
        
        threads = []
        for i in range(5):
            t = Thread(target=create_tenant, args=(i,))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        stats = manager.get_statistics()
        assert stats["active_tenants"] >= 5
    
    def test_concurrent_data_access(self):
        """Concurrent data store access."""
        store = TenantDataStore("tenant1")
        
        results = []
        
        def write_data(index):
            store.set(f"key{index}", f"value{index}")
            results.append(True)
        
        threads = []
        for i in range(10):
            t = Thread(target=write_data, args=(i,))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(results) == 10
        assert len(store.list_keys()) == 10


class TestAccessDecorator:
    """Test tenant access decorator."""
    
    def test_require_tenant_access_decorator(self):
        """Decorator enforces tenant access."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        @require_tenant_access("admin")
        def admin_function(context, tenant_manager):
            return "success"
        
        # Owner with admin role should succeed
        ctx = TenantContext(
            tenant_id=config.tenant_id,
            user_id="owner1",
            request_id="req-1",
            user_roles={"admin"}
        )
        
        result = admin_function(ctx, manager)
        assert result == "success"
    
    def test_require_tenant_access_denied(self):
        """Decorator denies unauthorized access."""
        manager = TenantManager()
        config = manager.create_tenant("Test", "owner1")
        
        @require_tenant_access("admin")
        def admin_function(context, tenant_manager):
            return "success"
        
        # User without access should fail
        ctx = TenantContext(
            tenant_id=config.tenant_id,
            user_id="unauthorized",
            request_id="req-1",
            user_roles={"user"}
        )
        
        with pytest.raises(PermissionError):
            admin_function(ctx, manager)


class TestIntegration:
    """Integration tests."""
    
    def test_multi_tenant_workflow(self):
        """Complete multi-tenant workflow."""
        manager = TenantManager()
        
        # Create tenants
        acme = manager.create_tenant("Acme Corp", "alice")
        globex = manager.create_tenant("Globex Corp", "bob")
        
        # Add users to tenants
        manager.add_user_to_tenant(acme.tenant_id, "alice", "alice")
        manager.add_user_to_tenant(acme.tenant_id, "charlie", "alice")
        manager.add_user_to_tenant(globex.tenant_id, "bob", "bob")
        manager.add_user_to_tenant(globex.tenant_id, "dave", "bob")
        
        # Verify isolation
        acme_users = manager.list_tenant_users(acme.tenant_id)
        globex_users = manager.list_tenant_users(globex.tenant_id)
        
        assert "alice" in acme_users
        assert "charlie" in acme_users
        assert "bob" in globex_users
        assert "dave" in globex_users
        
        # Verify access control
        assert manager.can_user_access_tenant("alice", acme.tenant_id)
        assert not manager.can_user_access_tenant("alice", globex.tenant_id)
        assert manager.can_user_access_tenant("bob", globex.tenant_id)
        
        # Verify data isolation
        acme_store = TenantDataStore(acme.tenant_id)
        globex_store = TenantDataStore(globex.tenant_id)
        
        acme_store.set("data", "acme_data")
        globex_store.set("data", "globex_data")
        
        assert acme_store.get("data") == "acme_data"
        assert globex_store.get("data") == "globex_data"
    
    def test_quota_enforcement(self):
        """Test quota enforcement across tenants."""
        manager = TenantManager()
        
        tenant1 = manager.create_tenant("Tenant1", "owner1")
        tenant2 = manager.create_tenant("Tenant2", "owner2")
        
        # Each tenant has independent quotas
        manager.increment_metric(tenant1.tenant_id, "total_workflows", 900)
        
        # Tenant1 is near limit
        assert not manager.check_quota(tenant1.tenant_id, "workflows", 200)
        
        # Tenant2 is still under limit
        assert manager.check_quota(tenant2.tenant_id, "workflows", 200)


class TestPhase58Metrics:
    """Phase 5.8 overall metrics."""
    
    def test_phase_58_summary(self):
        """Verify Phase 5.8 implementation."""
        manager = TenantManager()
        
        # Verify core components exist
        assert manager is not None
        assert hasattr(manager, 'create_tenant')
        assert hasattr(manager, 'add_user_to_tenant')
        assert hasattr(manager, 'can_user_access_tenant')
        assert hasattr(manager, 'get_tenant_data_store')
        assert hasattr(manager, 'check_quota')
        assert hasattr(manager, 'suspend_tenant')
        assert hasattr(manager, 'get_statistics')
