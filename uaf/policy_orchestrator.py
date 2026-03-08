"""
Policy Orchestrator: Unified Decision Loop for Multi-Repo Collective Intelligence

This module orchestrates three policy domains before autonomous execution:
1. Routing Policy: Select model based on Merlin's routing contract
2. Budget Enforcement: Check/allocate quota before execution
3. Quality Gates: Define mandatory gate bundle per task type

Author: GitHub Copilot
Date: 2026-03-07
Version: 1.0.0 (Phase 1: Foundational Plumbing)
"""

from __future__ import annotations

import json
import sys
import hashlib
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from uaf.orchestrator_telemetry import get_orchestrator_telemetry


# ============================================================================
# Policy Decision Envelope
# ============================================================================


class RoutingProfile(str, Enum):
    """Routing profiles from Merlin routing contract."""

    ECONOMY_FIRST = "economy-first"
    QUALITY_FIRST = "quality-first"
    DEADLINE_FIRST = "deadline-first"


class TaskComplexity(str, Enum):
    """Task complexity levels."""

    SIMPLE = "simple"
    MEDIUM = "medium"
    HARD = "hard"
    ASYNC = "async"


class Deadline(str, Enum):
    """Task deadline urgency."""

    IMMEDIATE = "immediate"
    SOON = "soon"
    FLEXIBLE = "flexible"


@dataclass
class TaskMetadata:
    """Metadata for task routing decisions."""

    complexity: TaskComplexity = TaskComplexity.MEDIUM
    deadline: Deadline = Deadline.FLEXIBLE
    budget_ceiling: float = 1.0  # $ per run
    repo_type: str = "python"
    profile: RoutingProfile = RoutingProfile.ECONOMY_FIRST
    task_id: Optional[str] = None
    tenant_id: str = "default"
    has_federation_contract_changes: bool = False
    capability_id: str = "uaf.policy_orchestration"


@dataclass
class PolicyDecision:
    """Unified policy decision envelope."""

    model: str
    fallback_chain: List[str]
    budget_allocation_id: Optional[str]
    gate_bundle: List[Any]  # List[Gate] in Phase 3, List[str] in Phase 1-2
    estimated_cost: float
    routing_profile: RoutingProfile
    decision_reason: str
    routing_confidence_profile: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        # Convert Gate objects to dicts if present
        if self.gate_bundle and hasattr(self.gate_bundle[0], 'to_dict'):
            result['gate_bundle'] = [g.to_dict() for g in self.gate_bundle]
        return result


class EscalationError(Exception):
    """Raised when policy decision requires user intervention."""

    def __init__(self, reason: str, escalation_type: str = "blocker"):
        super().__init__(reason)
        self.reason = reason
        self.escalation_type = escalation_type


# ============================================================================
# Routing Policy: Merlin Contract Reader
# ============================================================================


class MerlinRoutingContractReader:
    """Read Merlin's routing contract and translate to model selection."""

    # Default routing policies from Merlin (economy-first, quality-first, deadline-first)
    # These are extracted from merlin_routing_contract.py observations
    ROUTING_POLICIES: Dict[str, Dict[str, List[str]]] = {
        "economy-first": {
            "simple": ["gemini-2.0-flash", "gpt-4o-mini", "claude-3-haiku"],
            "medium": ["gemini-2.0-flash", "gpt-4o", "claude-3.5-sonnet"],
            "hard": ["gpt-4o", "claude-3.5-sonnet", "gemini-2.0-flash"],
            "async": ["claude-3.5-sonnet", "gpt-4o", "gemini-2.0-flash"],
        },
        "quality-first": {
            "simple": ["gpt-4o", "claude-3.5-sonnet", "gemini-2.0-flash"],
            "medium": ["claude-3.5-sonnet", "gpt-4o", "gemini-2.0-flash"],
            "hard": ["claude-3.5-sonnet", "o1-mini", "gpt-4o"],
            "async": ["claude-3.5-sonnet", "o1-mini", "gpt-4o"],
        },
        "deadline-first": {
            "simple": ["gemini-2.0-flash", "gpt-4o-mini", "claude-3-haiku"],
            "medium": ["gemini-2.0-flash", "gpt-4o", "claude-3.5-sonnet"],
            "hard": ["gemini-2.0-flash", "gpt-4o", "claude-3.5-sonnet"],
            "async": ["gemini-2.0-flash", "gpt-4o", "claude-3.5-sonnet"],
        },
    }

    def __init__(self, merlin_root: Optional[Path] = None):
        """Initialize with optional Merlin repo root for live config reads."""
        self.merlin_root = merlin_root
        # Cache for live config (if available)
        self._cached_policies: Optional[Dict[str, Any]] = None

    def get_model_selection(
        self, profile: RoutingProfile, complexity: TaskComplexity
    ) -> Tuple[str, List[str]]:
        """
        Get model selection based on routing profile and task complexity.

        Returns:
            (primary_model, fallback_chain)
        """
        policy_key = profile.value
        complexity_key = complexity.value

        if policy_key not in self.ROUTING_POLICIES:
            policy_key = "economy-first"  # Default fallback

        policy = self.ROUTING_POLICIES[policy_key]
        fallback_chain = policy.get(complexity_key, policy["medium"])

        if not fallback_chain:
            # Emergency fallback
            fallback_chain = ["gpt-4o", "claude-3.5-sonnet", "gemini-2.0-flash"]

        primary_model = fallback_chain[0]
        return primary_model, fallback_chain

    def read_live_config(self) -> Optional[Dict[str, Any]]:
        """
        Attempt to read live routing config from Merlin repo.

        Returns None if Merlin repo not available or config not parseable.
        """
        if not self.merlin_root or not self.merlin_root.exists():
            return None

        # Future: Parse merlin_routing_contract.py or a JSON export
        # For Phase 1, we use hardcoded policies above
        return None


# ============================================================================
# Budget Enforcement: Real Implementation (Phase 2)
# ============================================================================


class BudgetEnforcer:
    """Budget enforcement with allocate/commit/rollback pattern (Phase 2)."""

    def __init__(self, tenant_manager=None):
        """
        Initialize budget enforcer with optional tenant manager.

        Args:
            tenant_manager: TenantManager instance (optional for Phase 1 compatibility)
        """
        self.tenant_manager = tenant_manager

    def check_budget(
        self, tenant_id: str, estimated_cost: float, task_id: Optional[str] = None
    ) -> Optional[str]:
        """
        Check if tenant has sufficient budget and reserve allocation.

        Args:
            tenant_id: Tenant ID
            estimated_cost: Estimated cost in $
            task_id: Optional task ID for tracking

        Returns:
            allocation_id if budget available, None otherwise
        """
        # Phase 2: Use real tenant manager if available
        if self.tenant_manager:
            return self.tenant_manager.allocate_budget(
                tenant_id, estimated_cost, task_id
            )

        # Phase 1 fallback: Always approve
        return f"alloc_{tenant_id}_{int(estimated_cost * 1000)}"

    def commit(self, allocation_id: str, actual_cost: Optional[float] = None) -> bool:
        """
        Commit budget allocation and finalize deduction.

        Args:
            allocation_id: Allocation ID from check_budget()
            actual_cost: Actual cost (if different from estimate)

        Returns:
            True if committed successfully
        """
        if self.tenant_manager:
            return self.tenant_manager.commit_budget(allocation_id, actual_cost)
        # Phase 1 fallback: Always succeed
        return True

    def rollback(self, allocation_id: str, reason: str = "execution_failed") -> bool:
        """
        Rollback budget allocation and release reservation.

        Args:
            allocation_id: Allocation ID from check_budget()
            reason: Reason for rollback

        Returns:
            True if rolled back successfully
        """
        if self.tenant_manager:
            return self.tenant_manager.rollback_budget(allocation_id, reason)
        # Phase 1 fallback: Always succeed
        return True

    def get_budget_status(self, tenant_id: str) -> Optional[Dict[str, float]]:
        """
        Get current budget status for tenant.

        Returns:
            Dict with budget metrics, or None if not available
        """
        if self.tenant_manager:
            return self.tenant_manager.get_budget_status(tenant_id)
        # Phase 1 fallback: Return mock data
        return {
            "max_budget_per_day": 100.0,
            "max_budget_per_run": 5.0,
            "budget_spent_today": 0.0,
            "budget_reserved": 0.0,
            "remaining_daily": 100.0,
            "utilization_percent": 0.0,
        }

    def estimate_cost(self, model: str, complexity: TaskComplexity) -> float:
        """
        Estimate cost in $ based on model and complexity.

        Phase 2: Enhanced with more accurate estimates
        """
        # Rough cost per run estimates ($/run)
        MODEL_COSTS = {
            "gemini-2.0-flash": 0.01,
            "gpt-4o-mini": 0.02,
            "claude-3-haiku": 0.02,
            "gpt-4o": 0.10,
            "claude-3.5-sonnet": 0.15,
            "o1-mini": 0.30,
        }

        COMPLEXITY_MULTIPLIERS = {
            TaskComplexity.SIMPLE: 1.0,
            TaskComplexity.MEDIUM: 2.0,
            TaskComplexity.HARD: 4.0,
            TaskComplexity.ASYNC: 3.0,
        }

        base_cost = MODEL_COSTS.get(model, 0.10)
        multiplier = COMPLEXITY_MULTIPLIERS.get(complexity, 2.0)
        return base_cost * multiplier


# ============================================================================
# Quality Gates: Mandatory Gate Bundle (Phase 3)
# ============================================================================


@dataclass
class Gate:
    """Definition of a quality gate."""

    name: str
    description: str
    command: str
    args: List[str]
    severity: str = "error"
    timeout_seconds: int = 300
    retryable: bool = False
    required_env_vars: Optional[List[str]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class QualityGateRegistry:
    """Registry for mandatory quality gates per repo type."""

    # Phase 3: Read from Library/contracts/discovery/mandatory_gates.schema.json
    # Phase 1-2 fallback: Hardcoded gate bundles
    GATE_BUNDLES: Dict[str, List[str]] = {
        "python": ["lint:pylint", "type:pyright", "test:pytest"],
        "typescript": ["lint:eslint", "type:tsc", "test:jest"],
        "csharp": ["lint:dotnet-format", "build:dotnet-build", "test:dotnet-test"],
        "java": ["lint:checkstyle", "build:maven-compile", "test:maven-test"],
    }

    FEDERATION_CONTRACT_GATES = ["contract:validate_discovery_contracts"]

    def __init__(self, library_root: Optional[Path] = None):
        """
        Initialize gate registry with optional Library repo root.

        Args:
            library_root: Path to Library repo (for mandatory_gates.schema.json)
        """
        self.library_root = library_root
        self._cached_schema: Optional[Dict[str, Any]] = None

    def _load_gates_schema(self) -> Optional[Dict[str, Any]]:
        """Load mandatory gates schema from Library if available."""
        if not self.library_root or not self.library_root.exists():
            return None

        schema_path = (
            self.library_root / "contracts" / "discovery" / "mandatory_gates.schema.json"
        )
        if not schema_path.exists():
            return None

        try:
            with open(schema_path, "r") as f:
                return json.load(f)
        except Exception as e:
            print(f"Warning: Failed to load gates schema: {e}", file=sys.stderr)
            return None

    def get_mandatory_gates(
        self,
        repo_type: str,
        has_contract_changes: bool = False,
        changed_patterns: Optional[List[str]] = None,
    ) -> List[Gate]:
        """
        Get mandatory gate bundle for this task.

        Args:
            repo_type: Repository type (python, typescript, etc.)
            has_contract_changes: Whether federation contracts are modified
            changed_patterns: List of changed file patterns for scope gate matching

        Returns:
            List of Gate objects with full execution details
        """
        gates = []

        # Try loading from Library schema (Phase 3)
        if self._cached_schema is None:
            self._cached_schema = self._load_gates_schema()

        if self._cached_schema:
            # Phase 3: Read from schema
            repo_type_gates = (
                self._cached_schema.get("repo_type_gates", {})
                .get(repo_type, [])
            )
            gates.extend([Gate(**g) for g in repo_type_gates])

            # Check scope gates (e.g., federation contract changes)
            scope_gates = self._cached_schema.get("scope_gates", {})
            for scope_name, scope_config in scope_gates.items():
                trigger_patterns = scope_config.get("trigger_patterns", [])
                scope_gate_defs = scope_config.get("gates", [])

                # Check if any changed patterns match trigger patterns
                if has_contract_changes and scope_name == "federation_contracts":
                    gates.extend([Gate(**g) for g in scope_gate_defs])
                elif changed_patterns:
                    # Simple pattern matching (can be enhanced with glob matching)
                    for pattern in changed_patterns:
                        if any(trigger in pattern for trigger in trigger_patterns):
                            gates.extend([Gate(**g) for g in scope_gate_defs])
                            break
        else:
            # Phase 1-2 fallback: Use hardcoded gate names
            gate_names = self.GATE_BUNDLES.get(repo_type, self.GATE_BUNDLES["python"])
            if has_contract_changes:
                gate_names = gate_names + self.FEDERATION_CONTRACT_GATES

            # Convert gate names to Gate objects with minimal info
            gates.extend([
                Gate(
                    name=name,
                    description=f"Run {name}",
                    command=name.split(":")[1],  # Extract tool from "category:tool"
                    args=[],
                    severity="error",
                    timeout_seconds=300,
                )
                for name in gate_names
            ])

        return gates


# ============================================================================
# Policy Orchestrator: Unified Decision Loop
# ============================================================================


class PolicyOrchestrator:
    """
    Unified policy orchestrator for routing, budget, and quality gates.

    This is the single entry point for all policy decisions before execution.
    """

    def __init__(
        self,
        *,
        merlin_root: Optional[Path] = None,
        library_root: Optional[Path] = None,
        tenant_manager=None,
        telemetry=None,
    ):
        """
        Initialize orchestrator with optional repo roots for live config reads.

        Args:
            merlin_root: Path to Merlin repo (for routing policies)
            library_root: Path to Library repo (for gate contracts)
            tenant_manager: TenantManager instance (for real budget enforcement)
        """
        self.routing_reader = MerlinRoutingContractReader(merlin_root)
        self.budget_enforcer = BudgetEnforcer(tenant_manager)
        self.gate_registry = QualityGateRegistry(library_root)
        self.telemetry = telemetry or get_orchestrator_telemetry()

    def decide(self, task_metadata: TaskMetadata) -> PolicyDecision:
        """
        Make unified policy decision for a task.

        This is the main orchestration method that coordinates all three policy domains.

        Args:
            task_metadata: Task metadata with routing profile, complexity, budget, etc.

        Returns:
            PolicyDecision with model, fallback_chain, budget_allocation, gates

        Raises:
            EscalationError: If any policy check fails (fail-closed)
        """
        # Step 1: Routing Policy
        model, fallback_chain = self.routing_reader.get_model_selection(
            task_metadata.profile, task_metadata.complexity
        )

        task_id = task_metadata.task_id or "unknown"
        self.telemetry.emit_routing_decision(
            task_id=task_id,
            policy_profile=task_metadata.profile.value,
            selected_model=model,
            fallback_chain=fallback_chain,
            repo_type=task_metadata.repo_type,
            result="selected",
        )

        # Step 2: Budget Enforcement
        estimated_cost = self.budget_enforcer.estimate_cost(
            model, task_metadata.complexity
        )

        if estimated_cost > task_metadata.budget_ceiling:
            self.telemetry.emit_budget_allocation(
                task_id=task_id,
                tenant_id=task_metadata.tenant_id,
                estimated_cost=estimated_cost,
                actual_spend=None,
                result="budget_ceiling_exceeded",
                allocation_id=None,
            )
            raise EscalationError(
                f"Estimated cost ${estimated_cost:.2f} exceeds ceiling ${task_metadata.budget_ceiling:.2f}",
                escalation_type="budget_exceeded",
            )

        allocation_id = self.budget_enforcer.check_budget(
            task_metadata.tenant_id, estimated_cost, task_metadata.task_id
        )

        if not allocation_id:
            self.telemetry.emit_budget_allocation(
                task_id=task_id,
                tenant_id=task_metadata.tenant_id,
                estimated_cost=estimated_cost,
                actual_spend=None,
                result="budget_exhausted",
                allocation_id=None,
            )
            raise EscalationError(
                f"Budget insufficient for tenant {task_metadata.tenant_id}",
                escalation_type="budget_exhausted",
            )

        self.telemetry.emit_budget_allocation(
            task_id=task_id,
            tenant_id=task_metadata.tenant_id,
            estimated_cost=estimated_cost,
            actual_spend=None,
            result="reserved",
            allocation_id=allocation_id,
        )

        # Step 3: Quality Gates
        gate_bundle = self.gate_registry.get_mandatory_gates(
            task_metadata.repo_type, task_metadata.has_federation_contract_changes
        )

        # Step 4: Lane B dry-run confidence profile (non-enforcing)
        routing_confidence_profile = self._build_routing_confidence_profile(
            task_metadata=task_metadata,
            selected_model=model,
            estimated_cost=estimated_cost,
        )

        # Build decision
        decision = PolicyDecision(
            model=model,
            fallback_chain=fallback_chain,
            budget_allocation_id=allocation_id,
            gate_bundle=gate_bundle,
            estimated_cost=estimated_cost,
            routing_profile=task_metadata.profile,
            decision_reason=f"profile={task_metadata.profile.value}, complexity={task_metadata.complexity.value}",
            routing_confidence_profile=routing_confidence_profile,
        )

        return decision

    def _build_routing_confidence_profile(
        self,
        *,
        task_metadata: TaskMetadata,
        selected_model: str,
        estimated_cost: float,
    ) -> Dict[str, Any]:
        """
        Build routing.confidence.profile.v1 payload in dry-run mode.

        This payload is informational only and does not alter routing behavior.
        """
        base_confidence = {
            TaskComplexity.SIMPLE: 0.88,
            TaskComplexity.MEDIUM: 0.78,
            TaskComplexity.HARD: 0.62,
            TaskComplexity.ASYNC: 0.70,
        }
        profile_adjustment = {
            RoutingProfile.ECONOMY_FIRST: -0.03,
            RoutingProfile.QUALITY_FIRST: 0.05,
            RoutingProfile.DEADLINE_FIRST: -0.01,
        }
        model_risk = {
            "gemini-2.0-flash": 0.22,
            "gpt-4o-mini": 0.20,
            "claude-3-haiku": 0.19,
            "gpt-4o": 0.15,
            "claude-3.5-sonnet": 0.12,
            "o1-mini": 0.10,
        }

        raw_confidence = base_confidence.get(task_metadata.complexity, 0.75) + profile_adjustment.get(
            task_metadata.profile, 0.0
        )
        confidence_score = round(max(0.0, min(1.0, raw_confidence)), 3)

        ceiling = max(task_metadata.budget_ceiling, 0.01)
        cost_score = round(max(0.0, min(1.0, estimated_cost / ceiling)), 3)
        risk_score = round(max(0.0, min(1.0, model_risk.get(selected_model, 0.25))), 3)

        task_key = task_metadata.task_id or f"{task_metadata.tenant_id}:{task_metadata.capability_id}"
        digest = hashlib.sha256(task_key.encode("utf-8")).hexdigest()
        holdout_bucket = "holdout" if int(digest[:2], 16) < 51 else "primary"

        fallback_tier = "tier-0-primary"
        if confidence_score < 0.65:
            fallback_tier = "tier-1-fallback"
        if confidence_score < 0.5 or risk_score > 0.35:
            fallback_tier = "tier-2-safe"

        measured_at_utc = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        profile_hash = hashlib.sha256(
            f"{task_key}:{selected_model}:{measured_at_utc}".encode("utf-8")
        ).hexdigest()[:16]

        return {
            "schema_version": 1,
            "profile_id": f"rcp-{profile_hash}",
            "capability_id": task_metadata.capability_id,
            "confidence_score": confidence_score,
            "cost_score": cost_score,
            "risk_score": risk_score,
            "fallback_tier": fallback_tier,
            "holdout_bucket": holdout_bucket,
            "measured_at_utc": measured_at_utc,
            "model": selected_model,
            "routing_profile": task_metadata.profile.value,
            "complexity": task_metadata.complexity.value,
        }

    def approve_or_escalate(self, decision: PolicyDecision) -> bool:
        """
        Approve decision or escalate if any policy fails.

        Phase 1: Always approve (no hard enforcement yet)
        Phase 2+: Add fail-closed checks

        Returns:
            True if approved, False if escalated
        """
        # Phase 1: Always approve
        return True


# ============================================================================
# CLI for Testing
# ============================================================================


def main():
    """CLI for testing policy orchestrator."""
    if len(sys.argv) < 2:
        print("Usage: python policy_orchestrator.py <complexity> [profile] [repo_type]")
        print("  complexity: simple|medium|hard|async")
        print("  profile: economy-first|quality-first|deadline-first (default: economy-first)")
        print("  repo_type: python|typescript|csharp|java (default: python)")
        sys.exit(1)

    complexity = TaskComplexity(sys.argv[1])
    profile = RoutingProfile(sys.argv[2]) if len(sys.argv) > 2 else RoutingProfile.ECONOMY_FIRST
    repo_type = sys.argv[3] if len(sys.argv) > 3 else "python"

    task = TaskMetadata(
        complexity=complexity,
        profile=profile,
        repo_type=repo_type,
        budget_ceiling=1.0,
        task_id="test-001",
    )

    orchestrator = PolicyOrchestrator()

    try:
        decision = orchestrator.decide(task)
        print("✅ Policy Decision Approved:")
        print(json.dumps(decision.to_dict(), indent=2))
    except EscalationError as e:
        print(f"❌ Escalation Required: {e.reason}")
        print(f"   Type: {e.escalation_type}")
        sys.exit(1)


if __name__ == "__main__":
    main()
