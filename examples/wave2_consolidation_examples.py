"""Example implementations for Wave 2 consolidated modules.

These examples demonstrate how to use the new canonical modules:
- core.batch_datamodel
- core.manager_health_protocol  
- core.subsystem_interfaces
"""

from datetime import datetime
from typing import Dict, Any

# ============================================================================
# Example 1: Using Batch Datamodel
# ============================================================================

from core.batch_datamodel import (
    BatchResult,
    ResultStatus,
    BatchState,
    BatchStrategy,
    TaskComplexity,
    BatchPrediction,
)


def example_batch_result():
    """Example: Creating and using BatchResult."""
    # Create a batch result
    result = BatchResult(
        batch_id="batch_001",
        total_items=100,
        successful_items=95,
        failed_items=5,
    )
    
    # Access computed properties
    print(f"Success rate: {result.success_rate}%")  # 95.0
    print(f"Status: {result.status}")  # ResultStatus.PARTIAL
    
    return result


def example_batch_prediction():
    """Example: Creating batch prediction."""
    from datetime import timedelta
    from core.batch_datamodel import BatchOptimizationStrategy
    
    prediction = BatchPrediction(
        recommended_batch_size=50,
        estimated_cost=25.50,
        estimated_duration=timedelta(minutes=5),
        optimal_submission_time=datetime.now(),
        confidence=0.85,
        reasoning=["High system load", "Similar tasks recently succeeded"],
        optimization_strategy=BatchOptimizationStrategy.COST_OPTIMIZED,
        resource_requirements={"memory_mb": 512, "cpu_cores": 2},
    )
    
    print(f"Predicted batch size: {prediction.recommended_batch_size}")
    print(f"Confidence: {prediction.confidence * 100}%")
    
    return prediction


# ============================================================================
# Example 2: Using Manager Health Protocol
# ============================================================================

from core.manager_health_protocol import (
    StatusPayloadBuilder,
    LifecycleStateMixin,
    ManagerHealthContract,
    HealthStatus,
    HealthCheckResult,
    ValidationReport,
    ValidationResult,
    LifecycleState,
)


class ExampleService(ManagerHealthContract, LifecycleStateMixin):
    """Example service implementing the health protocol."""
    
    def __init__(self, service_name: str):
        LifecycleStateMixin.__init__(self)
        self.service_name = service_name
        self.request_count = 0
        self.error_count = 0
    
    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive status using fluent builder."""
        builder = StatusPayloadBuilder(self.service_name)
        
        # Build status payload
        payload = (builder
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(self._compute_health_status())
            .with_metric("requests_total", self.request_count)
            .with_metric("errors_total", self.error_count)
            .with_config("debug_mode", False)
            .with_dependency("database", "connected", "PostgreSQL ready")
            .build())
        
        return payload
    
    def validate(self) -> ValidationReport:
        """Validate service configuration."""
        report = ValidationReport(
            result=ValidationResult.VALID,
            valid=True,
            message="Service configuration valid",
        )
        
        # Add validation checks
        if self.request_count < 0:
            report.add_error("Invalid request count")
        
        if self.error_count / max(self.request_count, 1) > 0.1:
            report.add_warning("High error rate detected")
        
        return report
    
    def health_check(self) -> HealthCheckResult:
        """Perform health check."""
        is_healthy = (
            self.is_running() and
            self.error_count / max(self.request_count, 1) < 0.05
        )
        
        result = HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.DEGRADED,
            is_healthy=is_healthy,
            message="Service operational" if is_healthy else "Elevated error rate",
        )
        
        result.add_check("lifecycle", self.is_running())
        result.add_check("error_rate", self.error_count / max(self.request_count, 1) < 0.05)
        
        return result
    
    def start(self) -> None:
        """Start the service."""
        self._transition_state(LifecycleState.STARTING, {"timestamp": datetime.now()})
        # ... do initialization ...
        self._transition_state(LifecycleState.RUNNING)
    
    def stop(self) -> None:
        """Stop the service."""
        self._transition_state(LifecycleState.STOPPING)
        # ... do cleanup ...
        self._transition_state(LifecycleState.STOPPED)
    
    def _compute_health_status(self) -> HealthStatus:
        """Compute current health status."""
        if not self.is_running():
            return HealthStatus.UNHEALTHY
        
        error_rate = self.error_count / max(self.request_count, 1)
        if error_rate > 0.1:
            return HealthStatus.UNHEALTHY
        elif error_rate > 0.05:
            return HealthStatus.DEGRADED
        else:
            return HealthStatus.HEALTHY


def example_service_usage():
    """Example: Using the service with health protocol."""
    service = ExampleService("OrderService")
    
    # Start service
    service.start()
    
    # Get status
    status = service.get_status()
    print(f"Service: {status['service_name']}")
    print(f"Lifecycle: {status['lifecycle_state']}")
    print(f"Health: {status['health_status']}")
    
    # Validate
    validation = service.validate()
    print(f"Valid: {validation.valid}")
    
    # Health check
    health = service.health_check()
    print(f"Healthy: {health.is_healthy}")
    
    # Stop service
    service.stop()
    
    return service


# ============================================================================
# Example 3: Using Subsystem Interfaces
# ============================================================================

from core.subsystem_interfaces import (
    GameContext,
    GameState,
    DecisionPhase,
    Decision,
    DecisionEngine,
    GameOrchestrator,
    create_game_context,
    create_decision,
)


class SimpleDecisionEngine(DecisionEngine):
    """Example decision engine implementation."""
    
    def initialize(self, context: Dict[str, Any]) -> None:
        """Initialize engine."""
        self.context = context
        print(f"Decision engine initialized with context: {context}")
    
    def decide(self, game_context: GameContext) -> Decision:
        """Make a decision based on game state."""
        # Simple decision logic
        if game_context.get_progress_ratio() < 0.5:
            action = "explore"
            confidence = 0.7
        else:
            action = "exploit"
            confidence = 0.9
        
        decision = create_decision(
            phase=DecisionPhase.SELECTION,
            action=action,
            confidence=confidence,
            rationale=f"Progress at {game_context.get_progress_ratio():.0%}",
        )
        
        return decision
    
    def get_decision_rationale(self, decision_id: str) -> Dict[str, Any]:
        """Get decision rationale."""
        return {
            "decision_id": decision_id,
            "factors": ["progress_ratio", "historical_performance"],
            "confidence_breakdown": {"data_quality": 0.9, "model_certainty": 0.8},
        }


def example_subsystem_usage():
    """Example: Using subsystem interfaces."""
    # Create game context
    context = create_game_context(
        task_id="mission_001",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXPLORATION,
        env_state={"level": 1, "resources": 100},
    )
    
    # Initialize decision engine
    engine = SimpleDecisionEngine()
    engine.initialize({"strategy": "balanced"})
    
    # Make a decision
    decision = engine.decide(context)
    print(f"Decision: {decision.action} (confidence: {decision.confidence})")
    print(f"Rationale: {decision.rationale}")
    
    # Check if high confidence
    if decision.is_high_confidence(threshold=0.8):
        print("High confidence decision - proceeding")
    else:
        print("Low confidence - requesting human review")
    
    return decision


# ============================================================================
# Example 4: Composite Health Reporting
# ============================================================================

from core.manager_health_protocol import CompositeStatusReport


def example_composite_status():
    """Example: Aggregating status from multiple services."""
    # Create services
    service1 = ExampleService("DatabaseService")
    service2 = ExampleService("CacheService")
    
    service1.start()
    service2.start()
    
    # Create composite report
    report = CompositeStatusReport()
    report.add_component_status("database", service1.get_status())
    report.add_component_status("cache", service2.get_status())
    
    # Compute aggregate health
    aggregate = report.compute_aggregate_health()
    print(f"System-wide health: {aggregate}")
    
    # Convert to dict for API response
    response = report.to_dict()
    
    service1.stop()
    service2.stop()
    
    return response


# ============================================================================
# Main Demo
# ============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("Wave 2 Consolidation - Example Implementations")
    print("=" * 80)
    
    print("\n1. BATCH DATAMODEL EXAMPLES")
    print("-" * 80)
    example_batch_result()
    example_batch_prediction()
    
    print("\n2. MANAGER HEALTH PROTOCOL EXAMPLES")
    print("-" * 80)
    example_service_usage()
    
    print("\n3. SUBSYSTEM INTERFACE EXAMPLES")
    print("-" * 80)
    example_subsystem_usage()
    
    print("\n4. COMPOSITE STATUS REPORTING")
    print("-" * 80)
    example_composite_status()
    
    print("\n" + "=" * 80)
    print("Examples complete! All canonical modules demonstrated.")
    print("=" * 80)
