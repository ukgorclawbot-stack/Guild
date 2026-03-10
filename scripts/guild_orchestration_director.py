#!/usr/bin/env python3
"""
Guild Orchestration Director - Phase 5 Culmination

This is the intelligent, aware, and informed orchestrator that integrates ALL AAS components:
- Resource monitoring (Prometheus/Grafana metrics)
- Context gathering (tasks, git, roadmap, contracts)
- Policy orchestration (UAF integration)
- Multi-agent council decision system
- Federation and contract-based coordination
- NATS messaging for cross-module communication
- Workflow profile optimization

This represents the Phase 5 "Autonomy & Evolution" vision - a self-aware system that:
1. Monitors system health and resources continuously
2. Gathers context from all AAS modules
3. Makes intelligent routing decisions based on policy
4. Coordinates multi-agent workflows
5. Adapts workflow profiles based on conditions
6. Learns from outcomes to optimize future decisions

Architecture:
- Context Layer: Gathers state from all modules
- Intelligence Layer: Policy-driven decision making
- Coordination Layer: Multi-agent task orchestration
- Communication Layer: Contract-based federation via NATS
- Adaptation Layer: Dynamic workflow optimization
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional, cast
from urllib.request import Request, urlopen

# Setup paths
_DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_DEFAULT_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_DEFAULT_REPO_ROOT))

# Import Policy Orchestrator
try:
    from uaf.policy_orchestrator import (
        PolicyOrchestrator,
        TaskMetadata,
        TaskComplexity,
        RoutingProfile,
        Deadline,
    )
    POLICY_ORCHESTRATOR_AVAILABLE = True
except ImportError:
    POLICY_ORCHESTRATOR_AVAILABLE = False

# Import telemetry
try:
    from uaf.orchestrator_telemetry import get_orchestrator_telemetry
    TELEMETRY_AVAILABLE = True
except ImportError:
    TELEMETRY_AVAILABLE = False

# Import NATS for federation communication
try:
    import nats
    from nats.aio.client import Client as NATSClient
    NATS_AVAILABLE = True
except ImportError:
    NATS_AVAILABLE = False

# Optional schema validation for canonical record emission
try:
    from jsonschema import Draft202012Validator
    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class WorkloadProfile(Enum):
    """Current system workload classification"""
    IDLE = "idle"
    LIGHT = "light"
    MODERATE = "moderate"
    HEAVY = "heavy"
    CRITICAL = "critical"


class ContextDimension(Enum):
    """Dimensions of operational context"""
    RESOURCE = "resource"          # CPU, memory, idle time
    TASK = "task"                  # Guild task board state
    GIT = "git"                    # Repository states
    METRIC = "metric"              # Prometheus metrics
    ROADMAP = "roadmap"            # Strategic direction
    CONTRACT = "contract"          # Federation contracts
    WORKFLOW = "workflow"          # Active workflow profiles


@dataclass
class ResourceContext:
    """Current resource availability"""
    cpu_percent: Optional[float]
    memory_percent: Optional[float]
    idle_seconds: Optional[float]
    disk_usage_percent: Optional[float]
    network_latency_ms: Optional[float]
    timestamp: datetime = field(default_factory=datetime.now)

    @property
    def workload_profile(self) -> WorkloadProfile:
        """Classify current workload based on resources"""
        if self.cpu_percent is None:
            return WorkloadProfile.MODERATE
        
        if self.cpu_percent > 90:
            return WorkloadProfile.CRITICAL
        elif self.cpu_percent > 70:
            return WorkloadProfile.HEAVY
        elif self.cpu_percent > 40:
            return WorkloadProfile.MODERATE
        elif self.cpu_percent > 10:
            return WorkloadProfile.LIGHT
        else:
            return WorkloadProfile.IDLE


@dataclass
class TaskContext:
    """Guild task board state"""
    total_tasks: int
    urgent_count: int
    high_priority_count: int
    medium_priority_count: int
    low_priority_count: int
    claimed_count: int
    completed_today: int
    avg_completion_time_mins: Optional[float]
    timestamp: datetime = field(default_factory=datetime.now)

    @property
    def priority_pressure(self) -> float:
        """Calculate priority pressure score (0.0 to 1.0)"""
        if self.total_tasks == 0:
            return 0.0
        
        weights = {
            'urgent': 1.0,
            'high': 0.7,
            'medium': 0.4,
            'low': 0.1
        }
        
        pressure = (
            self.urgent_count * weights['urgent'] +
            self.high_priority_count * weights['high'] +
            self.medium_priority_count * weights['medium'] +
            self.low_priority_count * weights['low']
        ) / (self.total_tasks * weights['urgent'])
        
        return min(1.0, pressure)


@dataclass
class GitContext:
    """Repository state across federation"""
    repos: dict[str, dict[str, Any]]
    total_dirty_repos: int
    total_unmerged_branches: int
    total_ahead_commits: int
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class MetricsContext:
    """Prometheus metrics snapshot"""
    metrics_available: bool
    total_autopilot_cycles: int
    total_tasks_claimed: int
    total_escalations: int
    avg_cycle_duration_sec: Optional[float]
    policy_hit_rate: Optional[float]
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class RoadmapContext:
    """Strategic roadmap state"""
    current_phase: str
    phase_completion_pct: float
    active_milestones: list[str]
    blocked_items: int
    next_critical_path: Optional[str]
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class ContractContext:
    """Federation contract health"""
    total_contracts: int
    validated_contracts: int
    schema_violations: int
    stale_contracts: int
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class WorkflowContext:
    """Active workflow profile state"""
    active_profile: Optional[str]
    cycles_completed: int
    cycles_remaining: int
    time_budget_remaining_mins: Optional[float]
    supervisor_restarts: int
    last_heartbeat: Optional[datetime]
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class OmniscientContext:
    """Complete system context from all dimensions"""
    resource: ResourceContext
    task: TaskContext
    git: GitContext
    metrics: MetricsContext
    roadmap: RoadmapContext
    contract: ContractContext
    workflow: WorkflowContext
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary"""
        return {
            'resource': {
                'cpu_percent': self.resource.cpu_percent,
                'memory_percent': self.resource.memory_percent,
                'idle_seconds': self.resource.idle_seconds,
                'workload_profile': self.resource.workload_profile.value,
            },
            'task': {
                'total': self.task.total_tasks,
                'urgent': self.task.urgent_count,
                'priority_pressure': self.task.priority_pressure,
            },
            'git': {
                'dirty_repos': self.git.total_dirty_repos,
                'unmerged_branches': self.git.total_unmerged_branches,
            },
            'metrics': {
                'available': self.metrics.metrics_available,
                'cycles': self.metrics.total_autopilot_cycles,
            },
            'roadmap': {
                'phase': self.roadmap.current_phase,
                'completion': self.roadmap.phase_completion_pct,
            },
            'workflow': {
                'profile': self.workflow.active_profile,
                'cycles_remaining': self.workflow.cycles_remaining,
            },
            'timestamp': self.timestamp.isoformat(),
        }


class ContextGatherer:
    """Gathers context from all AAS dimensions"""

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root
        self.metrics_url = "http://localhost:8000/metrics"

    async def gather_resource_context(self) -> ResourceContext:
        """Gather resource metrics"""
        try:
            import psutil
            cpu = float(psutil.cpu_percent(interval=0.1))
            mem = float(psutil.virtual_memory().percent)
            disk = float(psutil.disk_usage('/').percent)
        except Exception:
            cpu = mem = disk = None

        # Get idle time (Windows)
        idle = self._get_idle_seconds_windows()

        return ResourceContext(
            cpu_percent=cpu,
            memory_percent=mem,
            idle_seconds=idle,
            disk_usage_percent=disk,
            network_latency_ms=None,  # TODO: implement
        )

    async def gather_task_context(self) -> TaskContext:
        """Gather Guild task board state"""
        task_dirs = [
            self.repo_root / "guild" / "tasks",
            self.repo_root / "Guild" / "tasks",
            self.repo_root.parent / "Guild" / "tasks",
            self.repo_root.parent / "Guild-standalone" / "tasks",
        ]
        guild_tasks_dir = next((d for d in task_dirs if d.exists()), None)

        if guild_tasks_dir is None:
            return TaskContext(0, 0, 0, 0, 0, 0, 0, None)

        tasks = list(guild_tasks_dir.glob("*.md"))
        urgent = high = medium = low = claimed = 0

        for task_file in tasks:
            try:
                content = task_file.read_text(encoding='utf-8')
                if '⚡ Urgent' in content or 'Priority: urgent' in content.lower():
                    urgent += 1
                elif 'Priority: high' in content.lower():
                    high += 1
                elif 'Priority: medium' in content.lower():
                    medium += 1
                elif 'Priority: low' in content.lower():
                    low += 1
                
                if 'Status: claimed' in content.lower():
                    claimed += 1
            except Exception:
                continue

        return TaskContext(
            total_tasks=len(tasks),
            urgent_count=urgent,
            high_priority_count=high,
            medium_priority_count=medium,
            low_priority_count=low,
            claimed_count=claimed,
            completed_today=0,  # TODO: parse from history
            avg_completion_time_mins=None,
        )

    async def gather_git_context(self) -> GitContext:
        """Gather git state from federation repos"""
        candidates = [
            self.repo_root,
            self.repo_root / "Guild",
            self.repo_root.parent / "Guild",
            self.repo_root.parent / "Guild-standalone",
            self.repo_root / "Library",
            self.repo_root / "Maelstrom",
            self.repo_root / "Workbench",
            self.repo_root / "Merlin",
            self.repo_root / "MyFortress",
            self.repo_root / "AndroidApp",
            self.repo_root.parent / "_external" / "opencode",
        ]
        repos_to_check = [p for p in candidates if (p / ".git").exists()]

        repos = {}
        dirty = unmerged = ahead = 0

        for repo_path in repos_to_check:
            try:
                import subprocess
                result = subprocess.run(
                    ["git", "status", "--porcelain=v1"],
                    cwd=str(repo_path),
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                is_dirty = bool(result.stdout.strip())
                if is_dirty:
                    dirty += 1

                repos[repo_path.name] = {
                    'dirty': is_dirty,
                    'path': str(repo_path),
                }
            except Exception:
                continue

        return GitContext(
            repos=repos,
            total_dirty_repos=dirty,
            total_unmerged_branches=0,  # TODO: implement
            total_ahead_commits=ahead,
        )

    async def gather_metrics_context(self) -> MetricsContext:
        """Gather Prometheus metrics"""
        try:
            req = Request(self.metrics_url, headers={'User-Agent': 'OrchestrationDirector/1.0'})
            with urlopen(req, timeout=2) as response:
                content = response.read().decode('utf-8')

                def _metric(name: str) -> Optional[float]:
                    # Parse simple prometheus sample lines: metric_name 123
                    m = re.search(rf"(?m)^{re.escape(name)}\s+(-?\d+(?:\.\d+)?)$", content)
                    return float(m.group(1)) if m else None

                cycles = _metric("guild_autopilot_cycles_total")
                claimed = _metric("guild_autopilot_tasks_claimed_total")
                escalations = _metric("guild_autopilot_escalations_total")
                avg_cycle = _metric("guild_autopilot_cycle_duration_seconds_avg")
                policy_hit_rate = _metric("policy_orchestrator_hit_rate")

                return MetricsContext(
                    metrics_available=True,
                    total_autopilot_cycles=int(cycles) if cycles is not None else 0,
                    total_tasks_claimed=int(claimed) if claimed is not None else 0,
                    total_escalations=int(escalations) if escalations is not None else 0,
                    avg_cycle_duration_sec=avg_cycle,
                    policy_hit_rate=policy_hit_rate,
                )
        except Exception:
            return MetricsContext(
                metrics_available=False,
                total_autopilot_cycles=0,
                total_tasks_claimed=0,
                total_escalations=0,
                avg_cycle_duration_sec=None,
                policy_hit_rate=None,
            )

    async def gather_roadmap_context(self) -> RoadmapContext:
        """Gather roadmap progress"""
        roadmap_path = self.repo_root / "docs" / "ROADMAP.md"
        
        try:
            if roadmap_path.exists():
                content = roadmap_path.read_text(encoding='utf-8')
                # Simple heuristic: look for phase markers
                if 'Phase 3' in content and '## Phase 3' in content:
                    return RoadmapContext(
                        current_phase="Phase 3",
                        phase_completion_pct=60.0,  # TODO: parse completion
                        active_milestones=[],
                        blocked_items=0,
                        next_critical_path="Policy Integration",
                    )
        except Exception:
            pass

        return RoadmapContext(
            current_phase="Unknown",
            phase_completion_pct=0.0,
            active_milestones=[],
            blocked_items=0,
            next_critical_path=None,
        )

    async def gather_contract_context(self) -> ContractContext:
        """Gather federation contract health"""
        contract_roots = [
            self.repo_root / "contracts" / "schema",
            self.repo_root / "Library" / "contracts" / "discovery",
            self.repo_root / "Library" / "contracts" / "governance",
            self.repo_root / "Library" / "contracts" / "runtime",
            self.repo_root / "Library" / "contracts" / "events",
            self.repo_root / "Library" / "contracts" / "capabilities",
        ]

        schema_files: list[Path] = []
        for root in contract_roots:
            if root.exists():
                schema_files.extend(root.glob("*.json"))

        if not schema_files:
            return ContractContext(0, 0, 0, 0)

        # De-duplicate while preserving deterministic ordering
        schema_files = sorted({p.resolve() for p in schema_files})
        validated = 0

        for schema_file in schema_files:
            try:
                content = json.loads(schema_file.read_text(encoding='utf-8'))
                if content.get('$schema'):
                    validated += 1
            except Exception:
                continue

        return ContractContext(
            total_contracts=len(schema_files),
            validated_contracts=validated,
            schema_violations=0,  # TODO: run validation
            stale_contracts=0,
        )

    async def gather_workflow_context(self) -> WorkflowContext:
        """Gather active workflow state"""
        heartbeat_dir = self.repo_root / ".opencode" / "runs" / "scheduler" / "heartbeats"
        
        if not heartbeat_dir.exists():
            return WorkflowContext(None, 0, 0, None, 0, None)

        # Find most recent heartbeat
        heartbeats = sorted(heartbeat_dir.glob("heartbeat-*.json"), reverse=True)
        
        if heartbeats:
            try:
                hb_data = json.loads(heartbeats[0].read_text(encoding='utf-8'))
                return WorkflowContext(
                    active_profile=hb_data.get('workflow_profile'),
                    cycles_completed=hb_data.get('cycles_completed', 0),
                    cycles_remaining=hb_data.get('cycles_remaining', 0),
                    time_budget_remaining_mins=hb_data.get('time_budget_remaining'),
                    supervisor_restarts=0,
                    last_heartbeat=datetime.fromisoformat(hb_data['timestamp']),
                )
            except Exception:
                pass

        return WorkflowContext(None, 0, 0, None, 0, None)

    async def gather_omniscient_context(self) -> OmniscientContext:
        """Gather complete system context from all dimensions"""
        logger.info("Gathering omniscient context from all AAS dimensions...")
        
        # Gather all dimensions in parallel
        gathered = await asyncio.gather(
            self.gather_resource_context(),
            self.gather_task_context(),
            self.gather_git_context(),
            self.gather_metrics_context(),
            self.gather_roadmap_context(),
            self.gather_contract_context(),
            self.gather_workflow_context(),
        )
        resource, task, git, metrics, roadmap, contract, workflow = cast(
            tuple[
                ResourceContext,
                TaskContext,
                GitContext,
                MetricsContext,
                RoadmapContext,
                ContractContext,
                WorkflowContext,
            ],
            gathered,
        )

        context = OmniscientContext(
            resource=resource,
            task=task,
            git=git,
            metrics=metrics,
            roadmap=roadmap,
            contract=contract,
            workflow=workflow,
        )

        logger.info(f"Context gathered - Workload: {resource.workload_profile.value}, "
                   f"Tasks: {task.total_tasks}, Priority Pressure: {task.priority_pressure:.2f}")
        
        return context

    def _get_idle_seconds_windows(self) -> Optional[float]:
        """Get Windows idle time"""
        if os.name != "nt":
            return None
        
        try:
            import ctypes

            class LASTINPUTINFO(ctypes.Structure):
                _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

            info = LASTINPUTINFO()
            info.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)) == 0:
                return None
            tick = ctypes.windll.kernel32.GetTickCount()
            elapsed_ms = int(tick) - int(info.dwTime)
            return max(0.0, float(elapsed_ms) / 1000.0)
        except Exception:
            return None


@dataclass
class CouncilDecision:
    """Multi-agent council decision"""
    decision: str
    confidence: float
    reasoning: dict[str, str]
    recommended_action: Optional[str]
    recommended_workflow: Optional[str]
    timestamp: datetime = field(default_factory=datetime.now)


class AgentCouncil:
    """Multi-agent decision council for autonomous coordination"""

    def __init__(self):
        self.agents = [
            "ResourceAgent",     # Monitors resource availability
            "TaskAgent",         # Analyzes task priorities
            "RoadmapAgent",      # Ensures strategic alignment
            "QualityAgent",      # Validates outcomes
            "FederationAgent",   # Coordinates cross-repo work
        ]

    async def deliberate(self, context: OmniscientContext) -> CouncilDecision:
        """Council deliberates on optimal action given context"""
        logger.info("Agent council deliberating...")

        votes = {}
        reasoning = {}

        # ResourceAgent vote
        if context.resource.workload_profile in [WorkloadProfile.IDLE, WorkloadProfile.LIGHT]:
            votes['ResourceAgent'] = 'aggressive'
            reasoning['ResourceAgent'] = f"Resources available (CPU: {context.resource.cpu_percent:.1f}%)"
        elif context.resource.workload_profile == WorkloadProfile.CRITICAL:
            votes['ResourceAgent'] = 'pause'
            reasoning['ResourceAgent'] = "System under heavy load"
        else:
            votes['ResourceAgent'] = 'balanced'
            reasoning['ResourceAgent'] = "Moderate resource utilization"

        # TaskAgent vote
        if context.task.priority_pressure > 0.7:
            votes['TaskAgent'] = 'aggressive'
            reasoning['TaskAgent'] = f"High priority pressure ({context.task.priority_pressure:.2f})"
        elif context.task.total_tasks == 0:
            votes['TaskAgent'] = 'pause'
            reasoning['TaskAgent'] = "No tasks available"
        else:
            votes['TaskAgent'] = 'balanced'
            reasoning['TaskAgent'] = f"{context.task.total_tasks} tasks available"

        # RoadmapAgent vote
        if context.roadmap.blocked_items > 0:
            votes['RoadmapAgent'] = 'conservative'
            reasoning['RoadmapAgent'] = f"{context.roadmap.blocked_items} blocked items"
        else:
            votes['RoadmapAgent'] = 'balanced'
            reasoning['RoadmapAgent'] = f"Phase {context.roadmap.current_phase} on track"

        # QualityAgent vote
        if context.git.total_dirty_repos > 3:
            votes['QualityAgent'] = 'conservative'
            reasoning['QualityAgent'] = f"{context.git.total_dirty_repos} repos with uncommitted changes"
        else:
            votes['QualityAgent'] = 'balanced'
            reasoning['QualityAgent'] = "Repositories in good state"

        # FederationAgent vote
        if context.contract.schema_violations > 0:
            votes['FederationAgent'] = 'pause'
            reasoning['FederationAgent'] = f"{context.contract.schema_violations} contract violations"
        else:
            votes['FederationAgent'] = 'balanced'
            reasoning['FederationAgent'] = f"{context.contract.validated_contracts}/{context.contract.total_contracts} contracts validated"

        # Tally votes
        vote_counts = {'aggressive': 0, 'balanced': 0, 'conservative': 0, 'pause': 0}
        for vote in votes.values():
            vote_counts[vote] += 1

        # Decision: majority wins
        decision = max(vote_counts.items(), key=lambda x: x[1])[0]
        confidence = vote_counts[decision] / len(votes)

        # Map decision to workflow
        workflow_map = {
            'aggressive': 'aggressive',
            'balanced': 'balanced',
            'conservative': 'conservative',
            'pause': None,
        }

        logger.info(f"Council decision: {decision} (confidence: {confidence:.2f})")
        logger.info(f"Votes: {vote_counts}")

        return CouncilDecision(
            decision=decision,
            confidence=confidence,
            reasoning=reasoning,
            recommended_action=decision,
            recommended_workflow=workflow_map.get(decision),
        )


class OrchestrationDirector:
    """
    Main orchestration director - Phase 5 culmination
    
    Integrates all AAS components into an intelligent, self-aware system:
    - Gathers context from all modules
    - Makes policy-driven decisions
    - Coordinates multi-agent workflows
    - Adapts to changing conditions
    - Learns from outcomes
    - Publishes state via NATS federation
    """

    def __init__(
        self,
        repo_root: Path,
        nats_url: Optional[str] = None,
        *,
        slot: int = 1,
        transition_cooldown_sec: int = 900,
        dry_run: bool = False,
    ):
        self.repo_root = repo_root
        self.gatherer = ContextGatherer(repo_root)
        self.council = AgentCouncil()
        self.policy_orchestrator = None
        self.nats_client: Optional[NATSClient] = None
        self.nats_url = nats_url or "nats://localhost:4222"
        self.slot = int(slot)
        self.transition_cooldown_sec = max(60, int(transition_cooldown_sec))
        self.dry_run = bool(dry_run)
        self._active_workflow: Optional[str] = None
        self._last_transition_utc: Optional[datetime] = None
        
        if POLICY_ORCHESTRATOR_AVAILABLE:
            self.policy_orchestrator = PolicyOrchestrator()
            logger.info("Policy Orchestrator enabled")

    @staticmethod
    def _id(prefix: str) -> str:
        return f"{prefix}-{uuid.uuid4().hex[:16]}"

    @staticmethod
    def _utc_iso() -> str:
        return f"{datetime.utcnow().isoformat()}Z"

    def _records_dir(self) -> Path:
        path = self.repo_root / ".opencode" / "runs" / "orchestration" / "records"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _write_record(self, category: str, record_id: str, data: dict[str, Any]) -> None:
        out_dir = self._records_dir() / category
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{record_id}.json"
        out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _schema_path(self, rel_path: str) -> Path:
        return self.repo_root / "Library" / rel_path

    def _validate_record_against_schema(self, record: dict[str, Any], schema_rel_path: str) -> bool:
        if not JSONSCHEMA_AVAILABLE:
            logger.warning("jsonschema unavailable; skipping schema validation")
            return True
        schema_path = self._schema_path(schema_rel_path)
        if not schema_path.exists():
            logger.warning(f"Schema not found; skipping validation: {schema_path}")
            return True
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            Draft202012Validator(schema).validate(record)
            return True
        except Exception as e:
            logger.error(f"Record validation failed ({schema_rel_path}): {e}")
            return False

    async def _publish_record(
        self,
        *,
        topic: str,
        kind: str,
        record: dict[str, Any],
        source_module: str,
    ) -> None:
        if not self.nats_client:
            return

        try:
            envelope = {
                "schemaName": "aas-comm-envelope",
                "schemaVersion": "1.0.0",
                "kind": kind,
                "topic": topic,
                "message_id": self._id("msg"),
                "emitted_utc": self._utc_iso(),
                "trace_id": f"trace-{datetime.now().timestamp()}",
                "payload": record,
                "source": {
                    "module_id": source_module,
                    "host": os.getenv("COMPUTERNAME", "unknown"),
                },
            }
            await self.nats_client.publish(topic, json.dumps(envelope).encode("utf-8"))
        except Exception as e:
            logger.error(f"Failed to publish record to {topic}: {e}")

    def _build_decision_record(self, context: OmniscientContext, decision: CouncilDecision) -> dict[str, Any]:
        target_systems = ["aas"]
        if decision.recommended_workflow in {"aggressive", "balanced", "conservative"}:
            target_systems.extend(["guild", "merlin"])

        priority = "p2"
        if decision.decision == "aggressive" or context.task.priority_pressure > 0.7:
            priority = "p1"
        if decision.decision == "pause":
            priority = "p0"

        return {
            "schema_version": 1,
            "decision_id": self._id("dec"),
            "issued_at_utc": self._utc_iso(),
            "issued_by": "library",
            "scope": "global",
            "priority": priority,
            "intent": f"Council decision={decision.decision}; workflow={decision.recommended_workflow or 'none'}",
            "target_systems": sorted(set(target_systems)),
            "contract_refs": [
                "contracts/governance/decision_record.v1.schema.json",
                "contracts/runtime/work_packet_record.v1.schema.json",
            ],
            "roadmap_ref": "docs/planning/OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md",
        }

    def _build_work_packet_record(
        self,
        *,
        decision_id: str,
        objective: str,
        target_workflow: str,
    ) -> dict[str, Any]:
        assigned_system = "guild" if target_workflow in {"aggressive", "balanced", "conservative"} else "aas"
        return {
            "schema_version": 1,
            "work_packet_id": self._id("wpk"),
            "created_at_utc": self._utc_iso(),
            "created_by": "aas",
            "decision_id": decision_id,
            "objective": objective,
            "frontier": "orchestration",
            "lane": "workflow-transition",
            "assigned_system": assigned_system,
            "status": "queued",
            "inputs": [
                "scripts/windows/start_guild_autopilot_workflow.ps1",
                "orchestration_config.yaml",
            ],
            "acceptance_criteria": [
                "Workflow launcher invoked successfully",
                "Target workflow reflected in heartbeat",
            ],
            "correlation_id": self._id("corr"),
        }

    def _build_roadmap_record(self, context: OmniscientContext) -> dict[str, Any]:
        state = "blocked" if context.roadmap.blocked_items > 0 else "active"
        return {
            "schema_version": 1,
            "record_id": self._id("rmr"),
            "captured_at_utc": self._utc_iso(),
            "frontier": (context.roadmap.current_phase or "unknown").replace(" ", "-").lower(),
            "lane": "orchestration",
            "owner_system": "aas",
            "state": state,
            "source_ref": "scripts/guild_orchestration_director.py",
            "notes": f"phase_completion_pct={context.roadmap.phase_completion_pct}",
        }

    async def connect_nats(self):
        """Connect to NATS for federation communication"""
        if not NATS_AVAILABLE:
            logger.warning("NATS not available - federation communication disabled")
            return
        
        try:
            self.nats_client = await nats.connect(self.nats_url)
            logger.info(f"✅ Connected to NATS: {self.nats_url}")
        except Exception as e:
            logger.warning(f"Failed to connect to NATS: {e}")
            self.nats_client = None

    async def disconnect_nats(self):
        """Disconnect from NATS"""
        if self.nats_client:
            await self.nats_client.close()
            logger.info("Disconnected from NATS")

    async def publish_context_snapshot(self, context: OmniscientContext):
        """Publish context snapshot to NATS for federation"""
        if not self.nats_client:
            return

        try:
            # Build AAS Comm Envelope
            envelope = {
                'schemaName': 'aas-comm-envelope',
                'schemaVersion': '1.0.0',
                'kind': 'orchestration.context.snapshot',
                'topic': 'aas.orchestration.context',
                'message_id': f"ctx-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                'emitted_utc': datetime.now().isoformat(),
                'trace_id': f"trace-{datetime.now().timestamp()}",
                'payload': context.to_dict(),
                'source': {
                    'module_id': 'orchestration-director',
                    'host': os.getenv('COMPUTERNAME', 'unknown'),
                }
            }

            await self.nats_client.publish(
                'aas.orchestration.context',
                json.dumps(envelope).encode('utf-8')
            )
            logger.debug("Context snapshot published to NATS")
        except Exception as e:
            logger.error(f"Failed to publish context to NATS: {e}")

    async def publish_council_decision(self, decision: CouncilDecision):
        """Publish council decision to NATS for federation"""
        if not self.nats_client:
            return

        try:
            envelope = {
                'schemaName': 'aas-comm-envelope',
                'schemaVersion': '1.0.0',
                'kind': 'orchestration.decision',
                'topic': 'aas.orchestration.decisions',
                'message_id': f"dec-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                'emitted_utc': datetime.now().isoformat(),
                'trace_id': f"trace-{datetime.now().timestamp()}",
                'payload': {
                    'decision': decision.decision,
                    'confidence': decision.confidence,
                    'reasoning': decision.reasoning,
                    'recommended_workflow': decision.recommended_workflow,
                },
                'source': {
                    'module_id': 'agent-council',
                    'host': os.getenv('COMPUTERNAME', 'unknown'),
                }
            }

            await self.nats_client.publish(
                'aas.orchestration.decisions',
                json.dumps(envelope).encode('utf-8')
            )
            logger.debug("Council decision published to NATS")
        except Exception as e:
            logger.error(f"Failed to publish decision to NATS: {e}")

    async def emit_decision_record(self, context: OmniscientContext, decision: CouncilDecision) -> dict[str, Any]:
        """Emit canonical Library vNext decision record."""
        record = self._build_decision_record(context, decision)
        if not self._validate_record_against_schema(
            record,
            "contracts/governance/decision_record.v1.schema.json",
        ):
            return record
        self._write_record("decision", str(record["decision_id"]), record)
        await self._publish_record(
            topic="aas.orchestration.records.decision.v1",
            kind="orchestration.record.decision.v1",
            record=record,
            source_module="orchestration-director",
        )
        return record

    async def emit_work_packet_record(self, record: dict[str, Any]) -> None:
        """Emit canonical work packet record for workflow transition actions."""
        if not self._validate_record_against_schema(
            record,
            "contracts/runtime/work_packet_record.v1.schema.json",
        ):
            return
        self._write_record("work-packet", str(record["work_packet_id"]), record)
        await self._publish_record(
            topic="aas.orchestration.records.work_packet.v1",
            kind="orchestration.record.work_packet.v1",
            record=record,
            source_module="orchestration-director",
        )

    async def emit_roadmap_record(self, context: OmniscientContext) -> None:
        """Emit canonical roadmap record from current cycle context."""
        record = self._build_roadmap_record(context)
        if not self._validate_record_against_schema(
            record,
            "contracts/governance/roadmap_record.v1.schema.json",
        ):
            return
        self._write_record("roadmap", str(record["record_id"]), record)
        await self._publish_record(
            topic="aas.orchestration.records.roadmap.v1",
            kind="orchestration.record.roadmap.v1",
            record=record,
            source_module="orchestration-director",
        )

    def _seconds_since_last_transition(self) -> Optional[float]:
        if self._last_transition_utc is None:
            return None
        return max(0.0, (datetime.now() - self._last_transition_utc).total_seconds())

    def _in_transition_cooldown(self) -> bool:
        elapsed = self._seconds_since_last_transition()
        return elapsed is not None and elapsed < float(self.transition_cooldown_sec)

    def _sync_active_workflow(self, context: OmniscientContext) -> None:
        if context.workflow.active_profile:
            self._active_workflow = str(context.workflow.active_profile)

    def _run_workflow_launcher(self, workflow: str) -> bool:
        launcher = self.repo_root / "scripts" / "windows" / "start_guild_autopilot_workflow.ps1"
        if not launcher.exists():
            logger.warning(f"Workflow launcher not found: {launcher}")
            return False

        command = [
            "pwsh",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(launcher),
            "-RepoPath",
            str(self.repo_root),
            "-Workflow",
            str(workflow),
            "-Slot",
            str(self.slot),
            "-Actor",
            "OrchestrationDirector",
        ]

        if self.dry_run:
            logger.info(f"[dry-run] would launch workflow: {workflow}")
            return True

        try:
            subprocess.Popen(command, cwd=str(self.repo_root))
            self._last_transition_utc = datetime.now()
            self._active_workflow = str(workflow)
            logger.info(f"✅ launched workflow transition -> {workflow} (slot {self.slot})")
            return True
        except Exception as e:
            logger.error(f"Failed to launch workflow '{workflow}': {e}")
            return False

    async def apply_decision(self, context: OmniscientContext, decision: CouncilDecision) -> None:
        """Apply council decision as an active orchestration action."""
        self._sync_active_workflow(context)

        decision_record = await self.emit_decision_record(context, decision)

        if decision.recommended_action == "pause":
            logger.info("Self-care mode: pause requested (no workflow transition executed).")
            return

        target = decision.recommended_workflow
        if not target:
            return

        if context.contract.schema_violations > 0:
            logger.warning("Blocking transition due to contract schema violations.")
            return

        if self._active_workflow == target:
            logger.info(f"Workflow already active: {target} (no-op)")
            return

        if self._in_transition_cooldown():
            remaining = int(float(self.transition_cooldown_sec) - float(self._seconds_since_last_transition() or 0))
            logger.info(f"Transition cooldown active ({remaining}s remaining), skipping workflow change.")
            return

        launched = self._run_workflow_launcher(target)
        if launched:
            work_packet = self._build_work_packet_record(
                decision_id=str(decision_record["decision_id"]),
                objective=f"Transition runtime workflow to '{target}'",
                target_workflow=target,
            )
            await self.emit_work_packet_record(work_packet)

    async def monitor_and_adapt(self, interval_sec: int = 60):
        """Continuous monitoring and adaptation loop"""
        logger.info(f"Starting orchestration director (monitor interval: {interval_sec}s)")
        
        # Connect to NATS
        await self.connect_nats()
        
        iteration = 0
        try:
            while True:
                iteration += 1
                logger.info(f"=== Orchestration Cycle {iteration} ===")

                try:
                    # 1. Gather omniscient context
                    context = await self.gatherer.gather_omniscient_context()

                    # 2. Publish context to NATS federation
                    await self.publish_context_snapshot(context)

                    # 3. Council deliberation
                    decision = await self.council.deliberate(context)

                    # 4. Publish decision to NATS federation
                    await self.publish_council_decision(decision)

                    # 5. Log decision and reasoning
                    logger.info(f"Decision: {decision.decision} (confidence: {decision.confidence:.2f})")
                    for agent, reason in decision.reasoning.items():
                        logger.info(f"  {agent}: {reason}")

                    # 6. Persist context snapshot
                    await self._persist_snapshot(context, decision)

                    # 6b. Emit roadmap record for canonical lane/frontier tracking
                    await self.emit_roadmap_record(context)

                    # 7. Take action based on decision (active orchestration)
                    await self.apply_decision(context, decision)

                except Exception as e:
                    logger.error(f"Orchestration cycle error: {e}", exc_info=True)

                # Wait for next cycle
                await asyncio.sleep(interval_sec)
        finally:
            await self.disconnect_nats()

    async def _persist_snapshot(self, context: OmniscientContext, decision: CouncilDecision):
        """Persist context snapshot and decision"""
        snapshot_dir = self.repo_root / ".opencode" / "runs" / "orchestration" / "snapshots"
        snapshot_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        snapshot_path = snapshot_dir / f"snapshot-{timestamp}.json"

        snapshot = {
            'context': context.to_dict(),
            'decision': {
                'decision': decision.decision,
                'confidence': decision.confidence,
                'reasoning': decision.reasoning,
                'recommended_workflow': decision.recommended_workflow,
            },
            'timestamp': timestamp,
        }

        snapshot_path.write_text(json.dumps(snapshot, indent=2), encoding='utf-8')
        logger.debug(f"Snapshot saved: {snapshot_path}")


async def main(
    repo_root: Path,
    interval_sec: int = 60,
    nats_url: Optional[str] = None,
    slot: int = 1,
    transition_cooldown_sec: int = 900,
    dry_run: bool = False,
) -> int:
    """
    Main entry point for orchestration director
    
    Args:
        repo_root: Root of AaroneousAutomationSuite repository
        interval_sec: Monitoring interval in seconds
        nats_url: NATS server URL (default: nats://localhost:4222)
    
    Returns:
        Exit code (0 for success)
    """
    logger.info("=" * 80)
    logger.info("Guild Orchestration Director - Phase 5 Autonomy & Evolution")
    logger.info("=" * 80)
    logger.info(f"Repository: {repo_root}")
    logger.info(f"Monitor Interval: {interval_sec}s")
    logger.info(f"NATS URL: {nats_url or 'nats://localhost:4222'}")
    logger.info("")

    director = OrchestrationDirector(
        repo_root,
        nats_url=nats_url,
        slot=slot,
        transition_cooldown_sec=transition_cooldown_sec,
        dry_run=dry_run,
    )
    
    try:
        await director.monitor_and_adapt(interval_sec=interval_sec)
        return 0
    except KeyboardInterrupt:
        logger.info("Shutdown requested by user")
        return 0
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Guild Orchestration Director - Phase 5 Culmination"
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=_DEFAULT_REPO_ROOT,
        help="AaroneousAutomationSuite repository root"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="Monitoring interval in seconds (default: 60)"
    )
    parser.add_argument(
        "--nats-url",
        type=str,
        default=None,
        help="NATS server URL (default: nats://localhost:4222)"
    )
    parser.add_argument(
        "--slot",
        type=int,
        default=1,
        help="Scheduler slot to orchestrate (default: 1)",
    )
    parser.add_argument(
        "--transition-cooldown-sec",
        type=int,
        default=900,
        help="Minimum seconds between workflow transitions (default: 900)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Evaluate and log transitions without launching workflows",
    )
    
    args = parser.parse_args()
    
    exit_code = asyncio.run(
        main(
            args.repo_root,
            args.interval,
            args.nats_url,
            slot=args.slot,
            transition_cooldown_sec=args.transition_cooldown_sec,
            dry_run=args.dry_run,
        )
    )
    sys.exit(exit_code)
