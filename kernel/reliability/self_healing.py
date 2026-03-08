"""
Self-Healing Automation System - Phase 3.6.5

The complete autonomous loop that connects all components:
- Merlin (Predictions)
- Reliability Kernel (SLO Monitoring)
- Guild (Execution)
- Learning Loop (Feedback)

This is the culmination of Phase 3.6 - a fully autonomous,
self-healing reliability system.

Flow:
1. Monitor SLOs continuously
2. Predict breaches using Merlin
3. Generate remediation plans
4. Execute via Guild (if high confidence)
5. Monitor outcomes
6. Learn and improve

"""

import asyncio
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json

# Import integration layers
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from kernel.reliability.merlin_integration import (
        MerlinReliabilityIntegration,
        DecisionConfidence,
        AutonomousDecision
    )
    from kernel.reliability.guild_integration import (
        GuildReliabilityIntegration,
        ExecutionStatus
    )
except ImportError:
    print("⚠️  Running without integration imports (demo mode)")
    MerlinReliabilityIntegration = None
    GuildReliabilityIntegration = None


@dataclass
class SelfHealingCycle:
    """Represents one complete self-healing cycle."""
    cycle_id: str
    started_at: datetime
    completed_at: Optional[datetime]
    
    # Monitoring
    metrics_snapshot: Dict[str, float]
    slo_compliance: Dict[str, float]
    
    # Prediction
    breach_predicted: bool
    prediction_confidence: float
    
    # Decision
    decision_made: bool
    decision_id: Optional[str]
    decision_confidence: Optional[str]
    
    # Execution
    execution_triggered: bool
    execution_id: Optional[str]
    execution_success: Optional[bool]
    
    # Learning
    feedback_recorded: bool
    outcome: str  # prevented_breach, resolved_breach, false_positive, failed


class SelfHealingSystem:
    """
    Autonomous self-healing reliability system.
    
    Continuously monitors, predicts, decides, executes, and learns to
    maintain system reliability without human intervention.
    """
    
    def __init__(
        self,
        merlin_endpoint: str = "http://localhost:8000",
        guild_root: str = "c:/Dev library/AaroneousAutomationSuite/Guild",
        confidence_threshold: float = 0.80,
        auto_execute: bool = True,
        check_interval: int = 60  # seconds
    ):
        """
        Initialize self-healing system.
        
        Args:
            merlin_endpoint: Merlin API endpoint
            guild_root: Guild repository path
            confidence_threshold: Min confidence for auto-execution
            auto_execute: Enable automatic remediation
            check_interval: How often to check SLOs (seconds)
        """
        self.check_interval = check_interval
        self.running = False
        
        # Initialize integrations
        if MerlinReliabilityIntegration:
            self.merlin = MerlinReliabilityIntegration(
                merlin_endpoint=merlin_endpoint,
                confidence_threshold=confidence_threshold
            )
        else:
            self.merlin = None
            
        if GuildReliabilityIntegration:
            self.guild = GuildReliabilityIntegration(
                guild_root=guild_root,
                auto_execute=auto_execute
            )
            # Register callback for learning
            self.guild.register_callback(self._on_execution_completed)
        else:
            self.guild = None
        
        # Track cycles
        self.cycles: List[SelfHealingCycle] = []
        self.cycle_history_file = Path("self_healing_history.json")
        
        # Metrics
        self.total_cycles = 0
        self.breaches_prevented = 0
        self.breaches_resolved = 0
        self.false_positives = 0
        self.failures = 0
        
        print(f"✅ Self-Healing System initialized")
        print(f"   Check interval: {check_interval}s")
        print(f"   Auto-execute: {auto_execute}")
        print(f"   Confidence threshold: {confidence_threshold * 100}%")
    
    async def start(self):
        """Start the self-healing loop."""
        print("\n" + "=" * 80)
        print("🤖 SELF-HEALING SYSTEM STARTING")
        print("=" * 80)
        print(f"System will check SLOs every {self.check_interval} seconds")
        print(f"Press Ctrl+C to stop")
        print("=" * 80 + "\n")
        
        self.running = True
        
        try:
            while self.running:
                await self._run_cycle()
                await asyncio.sleep(self.check_interval)
        except KeyboardInterrupt:
            print("\n\n⚠️  Received stop signal")
            await self.stop()
    
    async def stop(self):
        """Stop the self-healing loop."""
        print("\n" + "=" * 80)
        print("🛑 SELF-HEALING SYSTEM STOPPING")
        print("=" * 80)
        
        self.running = False
        
        # Save cycle history
        self._save_cycle_history()
        
        # Print final metrics
        self._print_metrics()
        
        print("\n✅ Self-healing system stopped")
    
    async def _run_cycle(self):
        """Run one complete self-healing cycle."""
        cycle_id = f"cycle-{datetime.now(timezone.utc).timestamp()}"
        
        print(f"\n{'─' * 80}")
        print(f"🔄 Starting cycle: {cycle_id}")
        print(f"   Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        cycle = SelfHealingCycle(
            cycle_id=cycle_id,
            started_at=datetime.now(timezone.utc),
            completed_at=None,
            metrics_snapshot={},
            slo_compliance={},
            breach_predicted=False,
            prediction_confidence=0.0,
            decision_made=False,
            decision_id=None,
            decision_confidence=None,
            execution_triggered=False,
            execution_id=None,
            execution_success=None,
            feedback_recorded=False,
            outcome="no_action_needed"
        )
        
        try:
            # Step 1: Monitor SLOs
            metrics = await self._collect_metrics()
            cycle.metrics_snapshot = metrics
            cycle.slo_compliance = self._calculate_slo_compliance(metrics)
            
            print(f"   📊 SLO Compliance:")
            for slo_name, compliance in cycle.slo_compliance.items():
                status = "✅" if compliance >= 0.99 else "⚠️"
                print(f"      {status} {slo_name}: {compliance * 100:.2f}%")
            
            # Step 2: Predict breaches
            if self.merlin:
                decision = await self.merlin.make_autonomous_decision(metrics)
                
                if decision:
                    cycle.breach_predicted = True
                    cycle.prediction_confidence = self.merlin._confidence_to_value(decision.confidence)
                    cycle.decision_made = True
                    cycle.decision_id = decision.decision_id
                    cycle.decision_confidence = decision.confidence.value
                    
                    print(f"\n   🔮 Breach predicted!")
                    print(f"      Confidence: {cycle.prediction_confidence * 100:.1f}%")
                    print(f"      Action: {decision.chosen_action}")
                    
                    # Step 3: Execute remediation
                    if self.guild and not decision.approval_required:
                        print(f"\n   🚀 Executing remediation...")
                        
                        # Create remediation from decision
                        remediation = self._decision_to_remediation(decision)
                        
                        execution = await self.guild.create_remediation_task(
                            asdict(decision),
                            remediation
                        )
                        
                        cycle.execution_triggered = True
                        cycle.execution_id = execution.execution_id
                        
                        # Wait for execution to complete
                        await asyncio.sleep(1)
                        
                        # Check execution status
                        execution = self.guild.get_execution(execution.execution_id)
                        if execution:
                            cycle.execution_success = execution.success
                            
                            if execution.success:
                                print(f"      ✅ Remediation successful!")
                                cycle.outcome = "prevented_breach"
                                self.breaches_prevented += 1
                            else:
                                print(f"      ❌ Remediation failed: {execution.error}")
                                cycle.outcome = "failed"
                                self.failures += 1
                    else:
                        print(f"\n   👤 Approval required - escalating to human")
                        cycle.outcome = "approval_required"
                
                else:
                    print(f"   ✅ No breach predicted - system healthy")
                    cycle.outcome = "no_action_needed"
            
            cycle.completed_at = datetime.now(timezone.utc)
            cycle.feedback_recorded = True
            
        except Exception as e:
            print(f"   ❌ Cycle error: {e}")
            cycle.outcome = "error"
            cycle.completed_at = datetime.now(timezone.utc)
        
        # Store cycle
        self.cycles.append(cycle)
        self.total_cycles += 1
        
        print(f"   ✅ Cycle completed: {cycle.outcome}")
    
    async def _collect_metrics(self) -> Dict[str, float]:
        """Collect current system metrics."""
        # Simulate metric collection
        # In production, this would query Prometheus
        import random
        
        # Simulate some variance to trigger predictions
        base_availability = 0.994 + random.uniform(-0.002, 0.002)
        base_latency = 180 + random.uniform(-20, 40)
        
        return {
            'availability': base_availability,
            'latency_p95': base_latency,
            'error_rate': 0.006 + random.uniform(-0.002, 0.002),
            'request_rate': 1000 + random.uniform(-100, 100)
        }
    
    def _calculate_slo_compliance(self, metrics: Dict[str, float]) -> Dict[str, float]:
        """Calculate SLO compliance from metrics."""
        return {
            'availability': metrics.get('availability', 1.0),
            'latency': 0.95 if metrics.get('latency_p95', 0) < 250 else 0.93,
            'error_rate': 1.0 - metrics.get('error_rate', 0.0)
        }
    
    def _decision_to_remediation(self, decision: Any) -> Dict[str, Any]:
        """Convert autonomous decision to remediation format."""
        # Parse decision to extract remediation details
        action = decision.chosen_action
        
        if "scale_up" in action.lower():
            strategy = "scale_up"
            steps = [
                "1. Verify current resource utilization",
                "2. Check cluster capacity",
                "3. Increase replica count by 50%",
                "4. Wait for new pods to become healthy",
                "5. Monitor metrics for 5 minutes"
            ]
        elif "circuit" in action.lower():
            strategy = "circuit_break"
            steps = [
                "1. Enable circuit breaker for failing service",
                "2. Verify fallback behavior",
                "3. Monitor error rates"
            ]
        else:
            strategy = "manual_intervention"
            steps = ["1. Escalate to on-call engineer"]
        
        return {
            'strategy': strategy,
            'description': action,
            'expected_impact': decision.expected_outcome,
            'risk_level': 'low',
            'estimated_duration': '5-10 minutes',
            'steps': steps,
            'rollback_plan': 'Revert changes if metrics worsen'
        }
    
    async def _on_execution_completed(self, execution: Any):
        """Callback when execution completes (for learning)."""
        print(f"\n   📚 Recording feedback for learning...")
        print(f"      Execution: {execution.execution_id}")
        print(f"      Success: {execution.success}")
        print(f"      Duration: {(execution.completed_at - execution.started_at).total_seconds():.1f}s")
        
        # TODO: Send feedback to Merlin for model improvement
        # This would update prediction models based on outcomes
    
    def _save_cycle_history(self):
        """Save cycle history to file."""
        if not self.cycles:
            return
        
        history = {
            'total_cycles': self.total_cycles,
            'breaches_prevented': self.breaches_prevented,
            'breaches_resolved': self.breaches_resolved,
            'false_positives': self.false_positives,
            'failures': self.failures,
            'cycles': [
                {
                    'cycle_id': cycle.cycle_id,
                    'started_at': cycle.started_at.isoformat(),
                    'outcome': cycle.outcome,
                    'breach_predicted': cycle.breach_predicted,
                    'execution_success': cycle.execution_success
                }
                for cycle in self.cycles[-100:]  # Keep last 100
            ]
        }
        
        self.cycle_history_file.write_text(json.dumps(history, indent=2))
        print(f"\n   💾 Saved cycle history to {self.cycle_history_file}")
    
    def _print_metrics(self):
        """Print system metrics."""
        if self.total_cycles == 0:
            return
        
        print("\n📊 Self-Healing Metrics:")
        print(f"   Total Cycles: {self.total_cycles}")
        print(f"   Breaches Prevented: {self.breaches_prevented}")
        print(f"   Breaches Resolved: {self.breaches_resolved}")
        print(f"   False Positives: {self.false_positives}")
        print(f"   Failures: {self.failures}")
        print(f"   Success Rate: {((self.breaches_prevented + self.breaches_resolved) / self.total_cycles * 100):.1f}%")


# Example usage
if __name__ == "__main__":
    async def demo():
        """Run a demo of the self-healing system (limited cycles)."""
        print("=" * 80)
        print("Self-Healing Automation System - Phase 3.6.5 Demo")
        print("=" * 80)
        print("\nRunning 3 demonstration cycles...")
        print("(In production, this would run continuously)")
        print("=" * 80)
        
        # Initialize system
        system = SelfHealingSystem(
            confidence_threshold=0.80,
            auto_execute=True,
            check_interval=5  # Faster for demo
        )
        
        # Run 3 cycles
        for i in range(3):
            await system._run_cycle()
            if i < 2:  # Don't sleep after last cycle
                await asyncio.sleep(2)
        
        # Stop and show metrics
        await system.stop()
    
    # Run demo
    asyncio.run(demo())
