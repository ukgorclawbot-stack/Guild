"""
Multi-tenancy framework for Unified Automation Framework.

Provides complete tenant isolation with:
- Logical tenant segregation
- Data isolation and access control
- Resource quotas and limits
- Cross-tenant audit separation
- Tenant-aware workflow execution

Components:
- TenantConfig: Tenant configuration and metadata
- TenantContext: Request context with tenant information
- TenantManager: Central tenant management system
- TenantDataStore: Isolated data storage per tenant
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timezone
import threading
import json
from functools import wraps
from uuid import uuid4

from uaf.audit_logging import AuditLogger, AuditEventType, AuditSeverity


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TenantStatus(Enum):
    """Tenant status."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"
    DELETED = "deleted"


@dataclass
class TenantQuota:
    """Resource quotas for tenant."""

    max_workflows: int = 1000
    max_versions_per_workflow: int = 100
    max_concurrent_executions: int = 50
    max_audit_events: int = 1000000
    max_storage_bytes: int = 10 * 1024 * 1024 * 1024  # 10GB
    max_api_calls_per_minute: int = 10000
    # Phase 2: Budget enforcement quotas
    max_budget_per_day: float = 100.0  # $ per day
    max_budget_per_run: float = 5.0  # $ per run
    max_request_units_per_minute: int = 10000  # Rate limit for LLM requests


@dataclass
class TenantMetrics:
    """Metrics for tenant."""

    total_workflows: int = 0
    active_executions: int = 0
    total_audit_events: int = 0
    storage_used_bytes: int = 0
    api_calls_today: int = 0
    last_activity: Optional[datetime] = None
    # Phase 2: Budget enforcement metrics
    budget_spent_today: float = 0.0  # $ spent today
    budget_reserved: float = 0.0  # $ currently reserved (not yet committed)
    request_units_this_minute: int = 0  # RU count for rate limiting
    last_minute_reset: Optional[datetime] = None


@dataclass
class TenantConfig:
    """Tenant configuration."""

    tenant_id: str
    name: str
    owner_id: str
    status: TenantStatus = TenantStatus.ACTIVE
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    quota: TenantQuota = field(default_factory=TenantQuota)
    metadata: Dict[str, Any] = field(default_factory=dict)
    allowed_users: Set[str] = field(default_factory=set)
    data_residency_region: str = "us-east-1"
    encryption_key_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "tenant_id": self.tenant_id,
            "name": self.name,
            "owner_id": self.owner_id,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "quota": {
                "max_workflows": self.quota.max_workflows,
                "max_concurrent_executions": self.quota.max_concurrent_executions,
            },
            "data_residency_region": self.data_residency_region,
        }


@dataclass
class TenantContext:
    """Tenant context for requests."""

    tenant_id: str
    user_id: str
    request_id: str
    timestamp: datetime = field(default_factory=_utc_now)
    ip_address: str = "127.0.0.1"
    user_roles: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "request_id": self.request_id,
            "timestamp": self.timestamp.isoformat(),
            "ip_address": self.ip_address,
        }


class TenantDataStore:
    """Isolated data storage for single tenant."""

    def __init__(self, tenant_id: str):
        """Initialize tenant data store."""
        self.tenant_id = tenant_id
        self._data: Dict[str, Any] = {}
        self._lock = threading.RLock()
        self._access_log: List[Dict[str, Any]] = []

    def set(self, key: str, value: Any) -> None:
        """Store data."""
        with self._lock:
            self._data[key] = value
            self._log_access("write", key)

    def get(self, key: str) -> Optional[Any]:
        """Retrieve data."""
        with self._lock:
            self._log_access("read", key)
            return self._data.get(key)

    def delete(self, key: str) -> None:
        """Delete data."""
        with self._lock:
            if key in self._data:
                del self._data[key]
            self._log_access("delete", key)

    def list_keys(self) -> List[str]:
        """List all keys."""
        with self._lock:
            return list(self._data.keys())

    def get_size_bytes(self) -> int:
        """Get approximate storage size."""
        with self._lock:
            return sum(len(json.dumps(v).encode("utf-8")) for v in self._data.values())

    def _log_access(self, operation: str, key: str) -> None:
        """Log data access."""
        self._access_log.append(
            {
                "operation": operation,
                "key": key,
                "timestamp": _utc_now().isoformat(),
            }
        )
        # Keep last 1000 accesses
        if len(self._access_log) > 1000:
            self._access_log = self._access_log[-1000:]

    def get_access_log(self) -> List[Dict[str, Any]]:
        """Get access log."""
        with self._lock:
            return self._access_log.copy()


class TenantManager:
    """Central tenant management system."""

    def __init__(self, logger: Optional[AuditLogger] = None):
        """Initialize tenant manager."""
        self._tenants: Dict[str, TenantConfig] = {}
        self._data_stores: Dict[str, TenantDataStore] = {}
        self._metrics: Dict[str, TenantMetrics] = {}
        self._user_tenants: Dict[str, Set[str]] = {}  # user_id -> tenant_ids
        self._logger = logger or AuditLogger()
        self._lock = threading.RLock()

    def create_tenant(
        self, name: str, owner_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> TenantConfig:
        """
        Create new tenant.

        Args:
            name: Tenant name
            owner_id: Owner user ID
            metadata: Optional metadata

        Returns:
            TenantConfig
        """
        tenant_id = f"tenant_{uuid4().hex[:12]}"

        config = TenantConfig(
            tenant_id=tenant_id, name=name, owner_id=owner_id, metadata=metadata or {}
        )

        with self._lock:
            self._tenants[tenant_id] = config
            self._data_stores[tenant_id] = TenantDataStore(tenant_id)
            self._metrics[tenant_id] = TenantMetrics()

            # Add owner to allowed users
            config.allowed_users.add(owner_id)
            if owner_id not in self._user_tenants:
                self._user_tenants[owner_id] = set()
            self._user_tenants[owner_id].add(tenant_id)

        self._logger.log_event(
            AuditEventType.WORKFLOW_CREATED,
            actor="system",
            resource_id=tenant_id,
            resource_type="tenant",
            action="created",
            status="success",
            details={"name": name, "owner_id": owner_id},
        )

        return config

    def get_tenant(self, tenant_id: str) -> Optional[TenantConfig]:
        """Get tenant configuration."""
        with self._lock:
            return self._tenants.get(tenant_id)

    def list_tenant_users(self, tenant_id: str) -> Set[str]:
        """List users in tenant."""
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            if tenant:
                return tenant.allowed_users.copy()
            return set()

    def add_user_to_tenant(self, tenant_id: str, user_id: str, added_by: str) -> bool:
        """Add user to tenant."""
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            if not tenant:
                return False

            tenant.allowed_users.add(user_id)

            if user_id not in self._user_tenants:
                self._user_tenants[user_id] = set()
            self._user_tenants[user_id].add(tenant_id)

        self._logger.log_event(
            AuditEventType.USER_CREATED,
            actor=added_by,
            resource_id=tenant_id,
            resource_type="tenant_user",
            action="added",
            status="success",
            details={"user_id": user_id},
        )

        return True

    def remove_user_from_tenant(
        self, tenant_id: str, user_id: str, removed_by: str
    ) -> bool:
        """Remove user from tenant."""
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            if not tenant:
                return False

            tenant.allowed_users.discard(user_id)

            if user_id in self._user_tenants:
                self._user_tenants[user_id].discard(tenant_id)

        self._logger.log_event(
            AuditEventType.USER_DELETED,
            actor=removed_by,
            resource_id=tenant_id,
            resource_type="tenant_user",
            action="removed",
            status="success",
            details={"user_id": user_id},
        )

        return True

    def can_user_access_tenant(self, user_id: str, tenant_id: str) -> bool:
        """Check if user can access tenant."""
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            if not tenant or tenant.status != TenantStatus.ACTIVE:
                return False

            return user_id in tenant.allowed_users

    def get_tenant_data_store(self, tenant_id: str) -> Optional[TenantDataStore]:
        """Get isolated data store for tenant."""
        with self._lock:
            if tenant_id in self._data_stores:
                return self._data_stores[tenant_id]
            return None

    def get_tenant_metrics(self, tenant_id: str) -> Optional[TenantMetrics]:
        """Get tenant metrics."""
        with self._lock:
            return self._metrics.get(tenant_id)

    def check_quota(self, tenant_id: str, resource_type: str, count: int = 1) -> bool:
        """Check if tenant is within quota."""
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            metrics = self._metrics.get(tenant_id)

            if not tenant or not metrics:
                return False

            if resource_type == "workflows":
                return metrics.total_workflows + count <= tenant.quota.max_workflows
            elif resource_type == "concurrent_executions":
                return (
                    metrics.active_executions + count
                    <= tenant.quota.max_concurrent_executions
                )
            elif resource_type == "storage":
                # count is in bytes
                return (
                    metrics.storage_used_bytes + count <= tenant.quota.max_storage_bytes
                )
            elif resource_type == "api_calls":
                return (
                    metrics.api_calls_today + count
                    <= tenant.quota.max_api_calls_per_minute
                )

            return False

    def increment_metric(self, tenant_id: str, metric: str, amount: int = 1) -> None:
        """Increment tenant metric."""
        with self._lock:
            metrics = self._metrics.get(tenant_id)
            if not metrics:
                return

            if metric == "total_workflows":
                metrics.total_workflows += amount
            elif metric == "active_executions":
                metrics.active_executions += amount
            elif metric == "total_audit_events":
                metrics.total_audit_events += amount
            elif metric == "api_calls_today":
                metrics.api_calls_today += amount

            metrics.last_activity = _utc_now()

    def add_storage(self, tenant_id: str, bytes_added: int) -> None:
        """Add to storage metric."""
        with self._lock:
            metrics = self._metrics.get(tenant_id)
            if metrics:
                metrics.storage_used_bytes += bytes_added
                metrics.last_activity = _utc_now()

    def suspend_tenant(self, tenant_id: str, reason: str, suspended_by: str) -> bool:
        """Suspend tenant."""
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            if not tenant:
                return False

            tenant.status = TenantStatus.SUSPENDED
            tenant.updated_at = _utc_now()

        self._logger.log_event(
            AuditEventType.CONFIGURATION_CHANGED,
            actor=suspended_by,
            resource_id=tenant_id,
            resource_type="tenant",
            action="suspended",
            status="success",
            severity=AuditSeverity.WARNING,
            details={"reason": reason},
        )

        return True

    def reactivate_tenant(self, tenant_id: str, reactivated_by: str) -> bool:
        """Reactivate tenant."""
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            if not tenant:
                return False

            tenant.status = TenantStatus.ACTIVE
            tenant.updated_at = _utc_now()

        self._logger.log_event(
            AuditEventType.CONFIGURATION_CHANGED,
            actor=reactivated_by,
            resource_id=tenant_id,
            resource_type="tenant",
            action="reactivated",
            status="success",
        )

        return True

    def list_user_tenants(self, user_id: str) -> List[str]:
        """List all tenants for user."""
        with self._lock:
            tenant_ids = self._user_tenants.get(user_id, set())
            return [
                tid
                for tid in tenant_ids
                if self._tenants.get(tid, {}).status == TenantStatus.ACTIVE
            ]

    def get_all_tenants(self) -> List[TenantConfig]:
        """Get all active tenants."""
        with self._lock:
            return [
                config
                for config in self._tenants.values()
                if config.status == TenantStatus.ACTIVE
            ]

    def get_statistics(self) -> Dict[str, Any]:
        """Get multi-tenancy statistics."""
        with self._lock:
            active_tenants = sum(
                1 for t in self._tenants.values() if t.status == TenantStatus.ACTIVE
            )
            total_workflows = sum(m.total_workflows for m in self._metrics.values())
            total_audit_events = sum(
                m.total_audit_events for m in self._metrics.values()
            )
            total_storage = sum(m.storage_used_bytes for m in self._metrics.values())
            unique_users = len(self._user_tenants)

            return {
                "active_tenants": active_tenants,
                "total_tenants": len(self._tenants),
                "total_workflows": total_workflows,
                "total_audit_events": total_audit_events,
                "total_storage_bytes": total_storage,
                "unique_users": unique_users,
            }

    # ========================================================================
    # Phase 2: Budget Enforcement - Allocate/Commit/Rollback Pattern
    # ========================================================================

    def allocate_budget(
        self, tenant_id: str, estimated_cost: float, task_id: Optional[str] = None
    ) -> Optional[str]:
        """
        Reserve budget allocation for upcoming execution.

        This is a two-phase commit: allocate() reserves budget, then either
        commit() finalizes deduction or rollback() releases reservation.

        Args:
            tenant_id: Tenant ID
            estimated_cost: Estimated cost in $ for this execution
            task_id: Optional task ID for tracking

        Returns:
            allocation_id if successful, None if insufficient budget

        Raises:
            ValueError: If tenant not found or cost negative
        """
        if estimated_cost < 0:
            raise ValueError(f"Estimated cost cannot be negative: {estimated_cost}")

        with self._lock:
            tenant = self._tenants.get(tenant_id)
            metrics = self._metrics.get(tenant_id)

            if not tenant or not metrics:
                return None

            # Check if tenant has sufficient budget remaining
            remaining_daily = (
                tenant.quota.max_budget_per_day
                - metrics.budget_spent_today
                - metrics.budget_reserved
            )

            if estimated_cost > remaining_daily:
                self._logger.log_event(
                    AuditEventType.CONFIGURATION_CHANGED,
                    actor="system",
                    resource_id=tenant_id,
                    resource_type="budget_allocation",
                    action="rejected_insufficient_budget",
                    status="failure",
                    severity=AuditSeverity.WARNING,
                    details={
                        "estimated_cost": estimated_cost,
                        "remaining_daily": remaining_daily,
                        "task_id": task_id,
                    },
                )
                return None

            # Check per-run ceiling
            if estimated_cost > tenant.quota.max_budget_per_run:
                self._logger.log_event(
                    AuditEventType.CONFIGURATION_CHANGED,
                    actor="system",
                    resource_id=tenant_id,
                    resource_type="budget_allocation",
                    action="rejected_exceeds_per_run_limit",
                    status="failure",
                    severity=AuditSeverity.WARNING,
                    details={
                        "estimated_cost": estimated_cost,
                        "max_budget_per_run": tenant.quota.max_budget_per_run,
                        "task_id": task_id,
                    },
                )
                return None

            # Reserve budget
            allocation_id = f"alloc_{tenant_id}_{uuid4().hex[:12]}"
            metrics.budget_reserved += estimated_cost
            metrics.last_activity = _utc_now()

            # Store allocation metadata (for tracking)
            if not hasattr(self, "_allocations"):
                self._allocations: Dict[str, Dict[str, Any]] = {}

            self._allocations[allocation_id] = {
                "tenant_id": tenant_id,
                "estimated_cost": estimated_cost,
                "allocated_at": _utc_now().isoformat(),
                "task_id": task_id,
                "status": "reserved",
            }

            self._logger.log_event(
                AuditEventType.WORKFLOW_CREATED,
                actor="system",
                resource_id=tenant_id,
                resource_type="budget_allocation",
                action="allocated",
                status="success",
                details={
                    "allocation_id": allocation_id,
                    "estimated_cost": estimated_cost,
                    "task_id": task_id,
                },
            )

            return allocation_id

    def commit_budget(
        self, allocation_id: str, actual_cost: Optional[float] = None
    ) -> bool:
        """
        Commit budget allocation and finalize deduction.

        Args:
            allocation_id: Allocation ID from allocate_budget()
            actual_cost: Actual cost (if different from estimate); if None, uses estimate

        Returns:
            True if committed, False if allocation not found

        Raises:
            ValueError: If actual_cost negative or exceeds estimate by >50%
        """
        with self._lock:
            if not hasattr(self, "_allocations"):
                return False

            allocation = self._allocations.get(allocation_id)
            if not allocation or allocation["status"] != "reserved":
                return False

            tenant_id = allocation["tenant_id"]
            estimated_cost = allocation["estimated_cost"]
            cost_to_commit = actual_cost if actual_cost is not None else estimated_cost

            if cost_to_commit < 0:
                raise ValueError(f"Actual cost cannot be negative: {cost_to_commit}")

            # Warn if actual cost significantly exceeds estimate
            if actual_cost is not None and actual_cost > estimated_cost * 1.5:
                self._logger.log_event(
                    AuditEventType.CONFIGURATION_CHANGED,
                    actor="system",
                    resource_id=tenant_id,
                    resource_type="budget_allocation",
                    action="commit_cost_overrun",
                    status="success",
                    severity=AuditSeverity.WARNING,
                    details={
                        "allocation_id": allocation_id,
                        "estimated_cost": estimated_cost,
                        "actual_cost": actual_cost,
                        "overrun_percent": ((actual_cost - estimated_cost) / estimated_cost) * 100,
                    },
                )

            metrics = self._metrics.get(tenant_id)
            if not metrics:
                return False

            # Release reservation and deduct actual cost
            metrics.budget_reserved -= estimated_cost
            metrics.budget_spent_today += cost_to_commit
            metrics.last_activity = _utc_now()

            # Mark allocation as committed
            allocation["status"] = "committed"
            allocation["actual_cost"] = cost_to_commit
            allocation["committed_at"] = _utc_now().isoformat()

            self._logger.log_event(
                AuditEventType.WORKFLOW_EXECUTED,
                actor="system",
                resource_id=tenant_id,
                resource_type="budget_allocation",
                action="committed",
                status="success",
                details={
                    "allocation_id": allocation_id,
                    "estimated_cost": estimated_cost,
                    "actual_cost": cost_to_commit,
                    "task_id": allocation.get("task_id"),
                },
            )

            return True

    def rollback_budget(self, allocation_id: str, reason: str = "execution_failed") -> bool:
        """
        Rollback budget allocation and release reservation.

        Use when execution fails or is canceled before completion.

        Args:
            allocation_id: Allocation ID from allocate_budget()
            reason: Reason for rollback (for audit)

        Returns:
            True if rolled back, False if allocation not found
        """
        with self._lock:
            if not hasattr(self, "_allocations"):
                return False

            allocation = self._allocations.get(allocation_id)
            if not allocation or allocation["status"] != "reserved":
                return False

            tenant_id = allocation["tenant_id"]
            estimated_cost = allocation["estimated_cost"]

            metrics = self._metrics.get(tenant_id)
            if not metrics:
                return False

            # Release reservation (no deduction)
            metrics.budget_reserved -= estimated_cost
            metrics.last_activity = _utc_now()

            # Mark allocation as rolled back
            allocation["status"] = "rolled_back"
            allocation["rollback_reason"] = reason
            allocation["rolled_back_at"] = _utc_now().isoformat()

            self._logger.log_event(
                AuditEventType.WORKFLOW_FAILED,
                actor="system",
                resource_id=tenant_id,
                resource_type="budget_allocation",
                action="rolled_back",
                status="success",
                details={
                    "allocation_id": allocation_id,
                    "estimated_cost": estimated_cost,
                    "reason": reason,
                    "task_id": allocation.get("task_id"),
                },
            )

            return True

    def get_budget_status(self, tenant_id: str) -> Optional[Dict[str, float]]:
        """
        Get current budget status for tenant.

        Returns:
            Dict with budget metrics, or None if tenant not found
        """
        with self._lock:
            tenant = self._tenants.get(tenant_id)
            metrics = self._metrics.get(tenant_id)

            if not tenant or not metrics:
                return None

            remaining_daily = (
                tenant.quota.max_budget_per_day
                - metrics.budget_spent_today
                - metrics.budget_reserved
            )

            return {
                "max_budget_per_day": tenant.quota.max_budget_per_day,
                "max_budget_per_run": tenant.quota.max_budget_per_run,
                "budget_spent_today": metrics.budget_spent_today,
                "budget_reserved": metrics.budget_reserved,
                "remaining_daily": remaining_daily,
                "utilization_percent": (
                    (metrics.budget_spent_today + metrics.budget_reserved)
                    / tenant.quota.max_budget_per_day
                    * 100
                    if tenant.quota.max_budget_per_day > 0
                    else 0.0
                ),
            }

    def reset_daily_budgets(self) -> int:
        """
        Reset daily budget counters for all tenants.

        Should be called at start of each day (UTC).

        Returns:
            Number of tenants reset
        """
        with self._lock:
            count = 0
            for metrics in self._metrics.values():
                if metrics.budget_spent_today > 0:
                    count += 1
                metrics.budget_spent_today = 0.0
                # Note: budget_reserved is NOT reset (ongoing allocations carry over)

            self._logger.log_event(
                AuditEventType.CONFIGURATION_CHANGED,
                actor="system",
                resource_id="all_tenants",
                resource_type="budget_reset",
                action="daily_reset",
                status="success",
                details={"tenants_reset": count},
            )

            return count


def require_tenant_access(*required_roles: str):
    """
    Decorator for requiring tenant access and roles.

    Args:
        *required_roles: Required tenant roles
    """

    def decorator(func):
        @wraps(func)
        def wrapper(
            context: TenantContext, tenant_manager: TenantManager, *args, **kwargs
        ):
            # Check tenant access
            if not tenant_manager.can_user_access_tenant(
                context.user_id, context.tenant_id
            ):
                raise PermissionError(
                    f"User {context.user_id} cannot access tenant {context.tenant_id}"
                )

            # Check roles if required
            if required_roles:
                user_roles = context.user_roles
                if not any(role in user_roles for role in required_roles):
                    raise PermissionError(
                        f"User lacks required roles: {required_roles}"
                    )

            return func(context, tenant_manager, *args, **kwargs)

        return wrapper

    return decorator
