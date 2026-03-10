"""Integration tests for Wave 2 canonical modules.

Tests real-world integration scenarios across:
- batch_datamodel
- manager_health_protocol
- subsystem_interfaces
"""

import pytest
from datetime import datetime, timedelta
from typing import Dict, Any

from core.batch_datamodel import (
    BatchResult,
    ResultStatus,
    BatchOptimizationStrategy,
    BatchPrediction,
)
from core.manager_health_protocol import (
    ManagerHealthContract,
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
    ValidationReport,
    ValidationResult,
    LifecycleState,
    CompositeStatusReport,
)
from core.subsystem_interfaces import (
    GameContext,
    GameState,
    DecisionPhase,
    Decision,
    DecisionEngine,
    create_game_context,
    create_decision,
)


# ============================================================================
# Mock Service for Testing
# ============================================================================


class MockBatchService(ManagerHealthContract, LifecycleStateMixin):
    """Mock service that processes batches and reports health."""
    
    def __init__(self, name: str):
        LifecycleStateMixin.__init__(self)
        self.name = name
        self.batches_processed = 0
        self.batches_failed = 0
        self._transition_state(LifecycleState.UNINITIALIZED)
    
    def process_batch(self, batch_result: BatchResult) -> bool:
        """Process a batch and update metrics."""
        if not self.is_running():
            return False
        
        # Always count as processed
        self.batches_processed += 1
        
        # Track failures separately
        if batch_result.status != ResultStatus.SUCCESS:
            self.batches_failed += 1
            return False
        
        return True
    
    def get_status(self) -> Dict[str, Any]:
        builder = StatusPayloadBuilder(self.name)
        return (builder
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(self._compute_health())
            .with_metric("batches_processed", self.batches_processed)
            .with_metric("batches_failed", self.batches_failed)
            .build())
    
    def validate(self) -> ValidationReport:
        report = ValidationReport(
            result=ValidationResult.VALID,
            valid=True,
            message=f"{self.name} configuration valid",
        )
        return report
    
    def health_check(self) -> HealthCheckResult:
        # Fix: handle case where no batches processed yet
        is_healthy = self.is_running() and (self.batches_processed == 0 or self.batches_failed <= self.batches_processed)
        result = HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.DEGRADED,
            is_healthy=is_healthy,
            message="Service operational" if is_healthy else "High failure rate",
        )
        result.add_check("running", self.is_running())
        result.add_check("low_failure_rate", self.batches_failed < self.batches_processed)
        return result
    
    def start(self) -> None:
        self._transition_state(LifecycleState.STARTING)
        self._transition_state(LifecycleState.RUNNING)
    
    def stop(self) -> None:
        self._transition_state(LifecycleState.STOPPING)
        self._transition_state(LifecycleState.STOPPED)
    
    def _compute_health(self) -> HealthStatus:
        if not self.is_running():
            return HealthStatus.UNHEALTHY
        
        # If no batches processed yet, assume healthy
        if self.batches_processed == 0:
            return HealthStatus.HEALTHY
        
        failure_rate = self.batches_failed / self.batches_processed
        if failure_rate > 0.5:
            return HealthStatus.UNHEALTHY
        elif failure_rate > 0.2:
            return HealthStatus.DEGRADED
        else:
            return HealthStatus.HEALTHY


class MockDecisionEngine(DecisionEngine):
    """Mock decision engine for testing."""
    
    def __init__(self):
        self.decisions_made = 0
    
    def initialize(self, context: Dict[str, Any]) -> None:
        self.context = context
    
    def decide(self, game_context: GameContext) -> Decision:
        self.decisions_made += 1
        # Use strict > to avoid boundary issues
        action = "exploit" if game_context.get_progress_ratio() > 0.5 else "explore"
        return create_decision(
            phase=game_context.phase,
            action=action,
            confidence=0.8,
            rationale=f"Decision #{self.decisions_made}",
        )
    
    def get_decision_rationale(self, decision_id: str) -> Dict[str, Any]:
        return {"decision_id": decision_id, "factors": ["progress", "context"]}


# ============================================================================
# Integration Tests
# ============================================================================


def test_batch_service_integration():
    """Test integration between batch_datamodel and manager_health_protocol."""
    # Create service
    service = MockBatchService("BatchProcessor")
    service.start()
    
    # Process successful batch
    result = BatchResult(
        batch_id="batch_001",
        total_items=100,
        successful_items=100,
        failed_items=0,
    )
    assert service.process_batch(result)
    
    # Check status
    status = service.get_status()
    assert status["service_name"] == "BatchProcessor"
    assert status["lifecycle_state"] == "running"
    assert status["health_status"] == "healthy"
    assert status["metrics"]["batches_processed"] == 1
    assert status["metrics"]["batches_failed"] == 0
    
    # Health check
    health = service.health_check()
    assert health.is_healthy
    assert health.status == HealthStatus.HEALTHY
    
    # Validation
    validation = service.validate()
    assert validation.valid
    
    service.stop()


def test_composite_health_reporting():
    """Test composite health reporting across multiple services."""
    # Create multiple services
    service1 = MockBatchService("Service1")
    service2 = MockBatchService("Service2")
    
    service1.start()
    service2.start()
    
    # Process batches with fully successful results
    batch1 = BatchResult("b1", 50, 50, 0)  # 100% success
    batch2 = BatchResult("b2", 100, 100, 0)  # 100% success
    
    success1 = service1.process_batch(batch1)
    success2 = service2.process_batch(batch2)
    assert success1
    assert success2
    
    # Create composite report
    report = CompositeStatusReport()
    report.add_component_status("service1", service1.get_status())
    report.add_component_status("service2", service2.get_status())
    
    # Compute aggregate health
    aggregate = report.compute_aggregate_health()
    assert aggregate == HealthStatus.HEALTHY
    
    # Convert to dict
    report_dict = report.to_dict()
    assert "components" in report_dict
    assert len(report_dict["components"]) == 2
    assert report_dict["aggregated_health"] == "healthy"
    
    service1.stop()
    service2.stop()


def test_decision_engine_with_context():
    """Test subsystem_interfaces decision engine integration."""
    # Create game context with max_steps for progress tracking
    context = create_game_context(
        task_id="mission_001",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXPLORATION,
        env_state={"level": 1, "resources": 100},
    )
    context.current_step = 0
    context.max_steps = 10
    
    # Create decision engine
    engine = MockDecisionEngine()
    engine.initialize({"strategy": "balanced"})
    
    # Make decisions at 0% progress
    decision1 = engine.decide(context)
    assert decision1.action == "explore"
    assert decision1.confidence == 0.8
    assert engine.decisions_made == 1
    
    # Update context progress to 50%
    context.current_step = 5
    
    decision2 = engine.decide(context)
    assert decision2.action == "explore"  # Still == 50% (not > 0.5)
    assert engine.decisions_made == 2
    
    # Update to >50% progress
    context.current_step = 6  # 6/10 = 0.6 > 0.5
    decision3 = engine.decide(context)
    assert decision3.action == "exploit"  # Now > 50%
    assert engine.decisions_made == 3


def test_batch_prediction_integration():
    """Test batch prediction with service integration."""
    # Create prediction
    prediction = BatchPrediction(
        recommended_batch_size=50,
        estimated_cost=25.50,
        estimated_duration=timedelta(minutes=5),
        optimal_submission_time=datetime.now(),
        confidence=0.85,
        reasoning=["System load optimal", "Historical success rate high"],
        optimization_strategy=BatchOptimizationStrategy.BALANCED,
        resource_requirements={"memory_mb": 512, "cpu_cores": 2},
    )
    
    # Validate prediction
    assert prediction.recommended_batch_size > 0
    assert prediction.confidence >= 0.0 and prediction.confidence <= 1.0
    assert len(prediction.reasoning) > 0
    
    # Create service and process predicted batch
    service = MockBatchService("PredictiveService")
    service.start()
    
    # Simulate processing batch based on prediction
    result = BatchResult(
        batch_id="predicted_batch",
        total_items=prediction.recommended_batch_size,
        successful_items=prediction.recommended_batch_size,
        failed_items=0,
    )
    
    success = service.process_batch(result)
    assert success
    
    # Verify service health after prediction-based processing
    health = service.health_check()
    assert health.is_healthy
    
    service.stop()


def test_lifecycle_state_transitions():
    """Test lifecycle state transitions across all protocols."""
    service = MockBatchService("LifecycleTest")
    
    # Initial state
    assert service.is_uninitialized()
    assert not service.is_running()
    
    # Start
    service.start()
    assert service.is_running()
    assert not service.is_stopped()
    
    # Check status during running
    status = service.get_status()
    assert status["lifecycle_state"] == "running"
    
    # Stop
    service.stop()
    assert service.is_stopped()
    assert not service.is_running()
    
    # Check status after stop
    status = service.get_status()
    assert status["lifecycle_state"] == "stopped"


def test_full_workflow_integration():
    """Test complete workflow integrating all three modules."""
    # 1. Create service with health protocol
    service = MockBatchService("WorkflowService")
    service.start()
    
    # 2. Create game context for decision making
    context = create_game_context(
        task_id="workflow_task",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXECUTION,
        env_state={"batch_size": 50},
    )
    
    # 3. Use decision engine
    engine = MockDecisionEngine()
    engine.initialize({"mode": "production"})
    decision = engine.decide(context)
    
    # 4. Create batch prediction
    prediction = BatchPrediction(
        recommended_batch_size=50,
        estimated_cost=10.0,
        estimated_duration=timedelta(minutes=2),
        optimal_submission_time=datetime.now(),
        confidence=0.9,
        reasoning=[f"Decision: {decision.action}"],
        optimization_strategy=BatchOptimizationStrategy.SPEED_OPTIMIZED,
        resource_requirements={"memory_mb": 256},
    )
    
    # 5. Execute batch
    result = BatchResult(
        batch_id="workflow_batch",
        total_items=prediction.recommended_batch_size,
        successful_items=prediction.recommended_batch_size,
        failed_items=0,
    )
    
    # 6. Process and verify
    success = service.process_batch(result)
    assert success
    
    # 7. Get comprehensive status
    status = service.get_status()
    assert status["health_status"] == "healthy"
    assert status["metrics"]["batches_processed"] == 1
    
    # 8. Validate everything
    validation = service.validate()
    assert validation.valid
    
    health = service.health_check()
    assert health.is_healthy
    
    # 9. Clean shutdown
    service.stop()
    assert service.is_stopped()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
