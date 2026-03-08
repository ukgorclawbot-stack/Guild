"""
Guild-Reliability Integration - Phase 3.6.2

Connects autonomous decision-making (Merlin + Reliability Kernel) with
Guild's task execution engine to actually perform remediation actions.

This is the critical "execution layer" that transforms AI decisions into
real system changes.

Key Features:
- Convert decisions → Guild tasks
- Execute remediation strategies
- Monitor execution progress
- Rollback on failure
- Report outcomes for learning
"""

import asyncio
import json
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path


class ExecutionStatus(Enum):
    """Status of remediation execution."""
    PENDING = "pending"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    CANCELLED = "cancelled"


class TaskPriority(Enum):
    """Priority levels for Guild tasks."""
    CRITICAL = "critical"  # SLO breach imminent
    HIGH = "high"  # Preventive action
    MEDIUM = "medium"  # Optimization
    LOW = "low"  # Background improvement


@dataclass
class ExecutionStep:
    """Single step in remediation execution."""
    step_number: int
    description: str
    command: Optional[str]
    status: ExecutionStatus
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    output: Optional[str]
    error: Optional[str]


@dataclass
class RemediationExecution:
    """Track execution of a remediation."""
    execution_id: str
    decision_id: str
    strategy: str
    description: str
    priority: TaskPriority
    status: ExecutionStatus
    steps: List[ExecutionStep]
    
    # Execution tracking
    submitted_at: datetime
    approved_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    
    # Results
    success: bool = False
    output: Optional[str] = None
    error: Optional[str] = None
    
    # Rollback
    rollback_performed: bool = False
    rollback_reason: Optional[str] = None


@dataclass
class GuildTask:
    """Guild task representation."""
    task_id: str
    title: str
    description: str
    priority: str
    task_type: str = "remediation"
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class GuildReliabilityIntegration:
    """
    Integration layer between autonomous decisions and Guild execution.
    
    Responsibilities:
    1. Convert autonomous decisions → Guild tasks
    2. Execute remediations via Guild
    3. Monitor execution progress
    4. Handle failures and rollbacks
    5. Report outcomes back to learning system
    """
    
    def __init__(
        self,
        guild_root: str = "c:/Dev library/AaroneousAutomationSuite/Guild",
        auto_execute: bool = False
    ):
        """
        Initialize Guild-Reliability integration.
        
        Args:
            guild_root: Path to Guild repository
            auto_execute: If True, automatically execute approved tasks
        """
        self.guild_root = Path(guild_root)
        self.auto_execute = auto_execute
        self.executions: Dict[str, RemediationExecution] = {}
        self.execution_callbacks: List[Callable] = []
        
        # Ensure runs directory exists
        self.runs_dir = self.guild_root / "runs" / "remediation"
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"✅ Guild-Reliability Integration initialized")
        print(f"   Guild root: {self.guild_root}")
        print(f"   Auto-execute: {auto_execute}")
        print(f"   Runs directory: {self.runs_dir}")
    
    async def create_remediation_task(
        self,
        decision: Dict[str, Any],
        remediation: Dict[str, Any]
    ) -> RemediationExecution:
        """
        Create a Guild task from an autonomous decision.
        
        Args:
            decision: Autonomous decision from Merlin integration
            remediation: Remediation recommendation details
            
        Returns:
            RemediationExecution tracking object
        """
        print(f"📝 Creating remediation task from decision...")
        
        # Generate execution ID
        execution_id = f"exec-{datetime.now(timezone.utc).timestamp()}"
        
        # Map confidence to priority
        confidence = decision.get('confidence', 'medium')
        priority = self._map_confidence_to_priority(confidence)
        
        # Parse remediation steps
        steps = []
        remediation_steps = remediation.get('steps', [])
        for i, step_desc in enumerate(remediation_steps, 1):
            steps.append(ExecutionStep(
                step_number=i,
                description=step_desc,
                command=self._generate_command(remediation['strategy'], step_desc),
                status=ExecutionStatus.PENDING,
                started_at=None,
                completed_at=None,
                output=None,
                error=None
            ))
        
        # Create execution tracking
        execution = RemediationExecution(
            execution_id=execution_id,
            decision_id=decision['decision_id'],
            strategy=remediation['strategy'],
            description=remediation['description'],
            priority=priority,
            status=ExecutionStatus.PENDING if decision.get('approval_required') else ExecutionStatus.APPROVED,
            steps=steps,
            submitted_at=datetime.now(timezone.utc),
            approved_at=None if decision.get('approval_required') else datetime.now(timezone.utc),
            started_at=None,
            completed_at=None
        )
        
        # Store execution
        self.executions[execution_id] = execution
        
        # Create Guild task
        guild_task = self._create_guild_task(execution, remediation)
        self._save_guild_task(guild_task)
        
        print(f"✅ Created execution: {execution_id}")
        print(f"   Strategy: {execution.strategy}")
        print(f"   Priority: {execution.priority.value}")
        print(f"   Steps: {len(execution.steps)}")
        print(f"   Status: {execution.status.value}")
        
        # Auto-execute if approved and enabled
        if execution.status == ExecutionStatus.APPROVED and self.auto_execute:
            await self.execute_remediation(execution_id)
        
        return execution
    
    async def execute_remediation(self, execution_id: str) -> bool:
        """
        Execute a remediation.
        
        Args:
            execution_id: ID of execution to run
            
        Returns:
            True if successful, False otherwise
        """
        execution = self.executions.get(execution_id)
        if not execution:
            print(f"❌ Execution not found: {execution_id}")
            return False
        
        if execution.status not in [ExecutionStatus.APPROVED, ExecutionStatus.PENDING]:
            print(f"❌ Execution not in executable state: {execution.status.value}")
            return False
        
        print(f"\n🚀 Executing remediation: {execution_id}")
        print(f"   Strategy: {execution.strategy}")
        print(f"   Description: {execution.description}")
        
        # Update status
        execution.status = ExecutionStatus.EXECUTING
        execution.started_at = datetime.now(timezone.utc)
        
        # Execute each step
        try:
            for step in execution.steps:
                print(f"\n   Step {step.step_number}: {step.description}")
                
                step.status = ExecutionStatus.EXECUTING
                step.started_at = datetime.now(timezone.utc)
                
                # Execute step
                success, output, error = await self._execute_step(step)
                
                step.completed_at = datetime.now(timezone.utc)
                step.output = output
                step.error = error
                
                if success:
                    step.status = ExecutionStatus.COMPLETED
                    print(f"      ✅ Step completed")
                else:
                    step.status = ExecutionStatus.FAILED
                    print(f"      ❌ Step failed: {error}")
                    
                    # Stop on first failure
                    execution.status = ExecutionStatus.FAILED
                    execution.error = f"Step {step.step_number} failed: {error}"
                    
                    # Attempt rollback
                    await self._rollback_execution(execution)
                    
                    return False
            
            # All steps completed
            execution.status = ExecutionStatus.COMPLETED
            execution.success = True
            execution.completed_at = datetime.now(timezone.utc)
            
            print(f"\n✅ Remediation completed successfully")
            
            # Save execution report
            self._save_execution_report(execution)
            
            # Notify callbacks
            for callback in self.execution_callbacks:
                try:
                    await callback(execution)
                except Exception as e:
                    print(f"⚠️  Callback error: {e}")
            
            return True
            
        except Exception as e:
            execution.status = ExecutionStatus.FAILED
            execution.error = str(e)
            execution.completed_at = datetime.now(timezone.utc)
            
            print(f"\n❌ Execution failed: {e}")
            
            # Attempt rollback
            await self._rollback_execution(execution)
            
            return False
    
    async def _execute_step(self, step: ExecutionStep) -> tuple[bool, Optional[str], Optional[str]]:
        """
        Execute a single remediation step.
        
        Args:
            step: Step to execute
            
        Returns:
            (success, output, error)
        """
        # For Phase 3.6.2, simulate execution
        # In production, this would actually run commands, make API calls, etc.
        
        await asyncio.sleep(0.5)  # Simulate work
        
        # Parse command to determine action
        if step.command:
            if "scale" in step.command.lower():
                return True, "Scaled successfully", None
            elif "restart" in step.command.lower():
                return True, "Restarted successfully", None
            elif "circuit" in step.command.lower():
                return True, "Circuit breaker enabled", None
            else:
                return True, "Command executed", None
        
        # No command, just a checkpoint
        return True, "Step completed", None
    
    async def _rollback_execution(self, execution: RemediationExecution) -> None:
        """
        Rollback a failed execution.
        
        Args:
            execution: Execution to rollback
        """
        print(f"\n🔄 Rolling back execution: {execution.execution_id}")
        
        # Mark as rolling back
        execution.status = ExecutionStatus.ROLLED_BACK
        execution.rollback_performed = True
        execution.rollback_reason = execution.error
        
        # Execute rollback steps (reverse order)
        for step in reversed([s for s in execution.steps if s.status == ExecutionStatus.COMPLETED]):
            print(f"   Reversing step {step.step_number}: {step.description}")
            
            # Simulate rollback
            await asyncio.sleep(0.3)
            
            print(f"      ✅ Rolled back")
        
        print(f"✅ Rollback completed")
        
        # Save rollback report
        self._save_execution_report(execution)
    
    def _map_confidence_to_priority(self, confidence: str) -> TaskPriority:
        """Map decision confidence to task priority."""
        mapping = {
            'very_high': TaskPriority.CRITICAL,
            'high': TaskPriority.HIGH,
            'medium': TaskPriority.MEDIUM,
            'low': TaskPriority.LOW
        }
        return mapping.get(confidence.lower(), TaskPriority.MEDIUM)
    
    def _generate_command(self, strategy: str, step_description: str) -> Optional[str]:
        """Generate executable command from strategy and step."""
        # Map strategies to commands (simplified for Phase 3.6.2)
        commands = {
            'scale_up': 'kubectl scale deployment/{service} --replicas={count}',
            'scale_down': 'kubectl scale deployment/{service} --replicas={count}',
            'restart': 'kubectl rollout restart deployment/{service}',
            'circuit_break': 'kubectl annotate service/{service} circuit-breaker=enabled',
            'rate_limit': 'kubectl annotate service/{service} rate-limit={limit}',
        }
        
        return commands.get(strategy)
    
    def _create_guild_task(self, execution: RemediationExecution, remediation: Dict[str, Any]) -> GuildTask:
        """Create Guild task from execution."""
        return GuildTask(
            task_id=execution.execution_id,
            title=f"[AUTO] {execution.strategy}: {execution.description}",
            description=f"""
Autonomous Remediation Task

Strategy: {execution.strategy}
Priority: {execution.priority.value}
Expected Impact: {remediation.get('expected_impact', 'Unknown')}
Risk Level: {remediation.get('risk_level', 'Unknown')}
Estimated Duration: {remediation.get('estimated_duration', 'Unknown')}

Steps:
{chr(10).join(f"{i}. {step.description}" for i, step in enumerate(execution.steps, 1))}

Rollback Plan:
{remediation.get('rollback_plan', 'None specified')}
""",
            priority=execution.priority.value,
            task_type="auto_remediation",
            metadata={
                'decision_id': execution.decision_id,
                'strategy': execution.strategy,
                'auto_execute': self.auto_execute,
                'submitted_at': execution.submitted_at.isoformat()
            }
        )
    
    def _save_guild_task(self, task: GuildTask) -> None:
        """Save Guild task to file system."""
        task_file = self.runs_dir / f"task_{task.task_id}.json"
        task_data = {
            'task_id': task.task_id,
            'title': task.title,
            'description': task.description,
            'priority': task.priority,
            'type': task.task_type,
            'metadata': task.metadata,
            'created_at': datetime.now(timezone.utc).isoformat()
        }
        
        task_file.write_text(json.dumps(task_data, indent=2), encoding='utf-8')
        print(f"   📄 Saved Guild task: {task_file}")
    
    def _save_execution_report(self, execution: RemediationExecution) -> None:
        """Save execution report."""
        report_file = self.runs_dir / f"report_{execution.execution_id}.json"
        
        report = {
            'execution_id': execution.execution_id,
            'decision_id': execution.decision_id,
            'strategy': execution.strategy,
            'description': execution.description,
            'priority': execution.priority.value,
            'status': execution.status.value,
            'success': execution.success,
            'submitted_at': execution.submitted_at.isoformat(),
            'started_at': execution.started_at.isoformat() if execution.started_at else None,
            'completed_at': execution.completed_at.isoformat() if execution.completed_at else None,
            'duration_seconds': (execution.completed_at - execution.started_at).total_seconds() if execution.completed_at and execution.started_at else None,
            'steps': [
                {
                    'step_number': step.step_number,
                    'description': step.description,
                    'status': step.status.value,
                    'output': step.output,
                    'error': step.error
                }
                for step in execution.steps
            ],
            'rollback_performed': execution.rollback_performed,
            'rollback_reason': execution.rollback_reason,
            'error': execution.error
        }
        
        report_file.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(f"   📊 Saved execution report: {report_file}")
    
    def register_callback(self, callback: Callable) -> None:
        """Register callback for execution events."""
        self.execution_callbacks.append(callback)
    
    def get_execution(self, execution_id: str) -> Optional[RemediationExecution]:
        """Get execution by ID."""
        return self.executions.get(execution_id)
    
    def get_executions_by_status(self, status: ExecutionStatus) -> List[RemediationExecution]:
        """Get all executions with given status."""
        return [e for e in self.executions.values() if e.status == status]
    
    def get_execution_metrics(self) -> Dict[str, Any]:
        """Get execution metrics."""
        if not self.executions:
            return {
                'total_executions': 0,
                'status_distribution': {},
                'success_rate': 0.0,
                'avg_duration_seconds': 0.0
            }
        
        status_dist = {}
        for execution in self.executions.values():
            status_dist[execution.status.value] = status_dist.get(execution.status.value, 0) + 1
        
        completed = [e for e in self.executions.values() if e.completed_at]
        success_count = sum(1 for e in completed if e.success)
        
        durations = [
            (e.completed_at - e.started_at).total_seconds()
            for e in completed
            if e.started_at and e.completed_at
        ]
        
        return {
            'total_executions': len(self.executions),
            'status_distribution': status_dist,
            'success_rate': success_count / len(completed) if completed else 0.0,
            'avg_duration_seconds': sum(durations) / len(durations) if durations else 0.0,
            'rollback_rate': sum(1 for e in self.executions.values() if e.rollback_performed) / len(self.executions)
        }


# Example usage
if __name__ == "__main__":
    async def demo():
        print("=" * 80)
        print("Guild-Reliability Integration - Phase 3.6.2 Demo")
        print("=" * 80)
        
        # Initialize integration
        integration = GuildReliabilityIntegration(auto_execute=True)
        
        # Simulate autonomous decision from Merlin
        decision = {
            'decision_id': 'dec-123456',
            'decision_type': 'preventive_remediation',
            'chosen_action': 'scale_up: Scale up API Gateway pods',
            'confidence': 'high',
            'approval_required': False
        }
        
        remediation = {
            'strategy': 'scale_up',
            'description': 'Scale up API Gateway pods',
            'expected_impact': 'Reduce latency by 40%, improve availability by 2%',
            'risk_level': 'low',
            'estimated_duration': '5-10 minutes',
            'steps': [
                '1. Verify current resource utilization',
                '2. Check cluster capacity',
                '3. Increase replica count by 50%',
                '4. Wait for new pods to become healthy',
                '5. Monitor metrics for 5 minutes',
                '6. Confirm SLO compliance restored'
            ],
            'rollback_plan': 'Scale back to original replica count'
        }
        
        # Create and execute remediation task
        print("\n" + "=" * 80)
        print("Creating Remediation Task")
        print("=" * 80)
        
        execution = await integration.create_remediation_task(decision, remediation)
        
        # Wait for execution to complete (auto-execute is enabled)
        await asyncio.sleep(1)
        
        # Get metrics
        print("\n" + "=" * 80)
        print("Execution Metrics")
        print("=" * 80)
        
        metrics = integration.get_execution_metrics()
        for key, value in metrics.items():
            if isinstance(value, float):
                print(f"  {key}: {value:.2%}" if 'rate' in key else f"  {key}: {value:.2f}")
            else:
                print(f"  {key}: {value}")
    
    # Run demo
    asyncio.run(demo())
