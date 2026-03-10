"""
Unified Orchestration System

Consolidates MasterOrchestrator, WorkflowOrchestrator, AsyncTaskOrchestrator, 
GameOrchestrator, and GameAutomationOrchestrator into a single, comprehensive
orchestration system that provides:
- Goal-to-implementation pipeline (from MasterOrchestrator)
- Capability-based workflow execution (from WorkflowOrchestrator)
- Resilience patterns (Circuit Breaker, Bulkhead, Retry from WorkflowOrchestrator)
- Async task management (from AsyncTaskOrchestrator)
- Domain-specific orchestration (game, automation, etc.)
- Batch processing and validation

This replaces multiple overlapping "orchestrator" implementations with one authoritative system.
"""

import asyncio
import uuid
from typing import Dict, List, Optional, Any, Callable, Awaitable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger

from core.resilience_primitives import CircuitBreaker, Bulkhead, StepStatus


class OrchestrationMode(Enum):
    """Orchestration execution modes."""
    GOAL_DRIVEN = "goal_driven"  # High-level goal → implementation pipeline
    WORKFLOW = "workflow"  # Step-by-step capability-based execution
    TASK_ASYNC = "task_async"  # Async task management
    DOMAIN_SPECIFIC = "domain_specific"  # Game, automation, etc.


class ResilientExecutionPolicy(Enum):
    """Resilience policies for execution."""
    CIRCUIT_BREAKER = "circuit_breaker"
    BULKHEAD = "bulkhead"
    RETRY = "retry"
    TIMEOUT = "timeout"
    FALLBACK = "fallback"


@dataclass
class OrchestrationStep:
    """
    Single step in an orchestration workflow.
    
    Combines best of WorkflowStep (capabilities, resilience) with extensibility
    for goal-driven and domain-specific orchestration.
    """
    step_id: str
    action: Callable[..., Awaitable[Any]]
    required_capabilities: List[str] = field(default_factory=list)
    timeout_s: float = 300.0
    retry_policy: Optional[Dict[str, Any]] = None
    continue_on_error: bool = False
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    

@dataclass
class StepResult:
    """Result of a single orchestration step."""
    step_id: str
    status: StepStatus
    output: Any = None
    error: Optional[str] = None
    duration_s: float = 0.0
    retries: int = 0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class OrchestrationContext:
    """Context for orchestration execution."""
    orchestration_id: str
    mode: OrchestrationMode
    goal: Optional[str] = None  # For GOAL_DRIVEN mode
    steps: List[OrchestrationStep] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    constraints: Dict[str, Any] = field(default_factory=dict)
    priority: float = 0.5  # 0.0-1.0
    correlation_id: Optional[str] = None
    deadline: Optional[datetime] = None


@dataclass
class OrchestrationResult:
    """Result of complete orchestration."""
    orchestration_id: str
    mode: OrchestrationMode
    status: str  # "success", "partial", "failed"
    step_results: List[StepResult] = field(default_factory=list)
    overall_duration_s: float = 0.0
    artifacts: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)


class CircuitBreaker:
    """Use canonical CircuitBreaker from resilience_primitives instead."""
    pass


class Bulkhead:
    """Use canonical Bulkhead from resilience_primitives instead."""
    pass


class UnifiedOrchestrator:
    """
    Unified orchestration system that consolidates all orchestrator implementations.
    
    Supports multiple modes:
    - GOAL_DRIVEN: High-level goal → decompose → implement → validate → deploy
    - WORKFLOW: Step-by-step capability-based execution with resilience
    - TASK_ASYNC: Async task management for background/parallel execution
    - DOMAIN_SPECIFIC: Custom domain logic (game automation, etc.)
    """

    def __init__(self, hub: Any):
        """Initialize the unified orchestrator."""
        self.hub = hub
        
        # Active orchestrations
        self.active_orchestrations: Dict[str, OrchestrationContext] = {}
        self.orchestration_history: List[OrchestrationResult] = []
        
        # Resilience components (now from canonical module)
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.bulkheads: Dict[str, Bulkhead] = {}
        
        # Configuration
        self.default_timeout_s = 300.0
        self.max_retries = 3
        self.max_concurrent_orchestrations = 50
        
        logger.info("🎭 Unified Orchestrator initialized")

    async def orchestrate(self, context: OrchestrationContext) -> OrchestrationResult:
        """
        Main orchestration entry point. Routes to appropriate handler based on mode.
        
        Args:
            context: Orchestration context with mode and parameters
            
        Returns:
            Orchestration result with status and outputs
        """
        logger.info(
            f"🎬 Starting orchestration {context.orchestration_id} "
            f"in {context.mode.value} mode"
        )
        
        start_time = datetime.now()
        self.active_orchestrations[context.orchestration_id] = context
        
        try:
            # Route to appropriate handler
            if context.mode == OrchestrationMode.GOAL_DRIVEN:
                result = await self._orchestrate_goal_driven(context)
            elif context.mode == OrchestrationMode.WORKFLOW:
                result = await self._orchestrate_workflow(context)
            elif context.mode == OrchestrationMode.TASK_ASYNC:
                result = await self._orchestrate_async_tasks(context)
            elif context.mode == OrchestrationMode.DOMAIN_SPECIFIC:
                result = await self._orchestrate_domain_specific(context)
            else:
                raise ValueError(f"Unknown orchestration mode: {context.mode}")
            
            # Calculate duration
            result.overall_duration_s = (datetime.now() - start_time).total_seconds()
            
            # Store in history
            self.orchestration_history.append(result)
            if len(self.orchestration_history) > 1000:
                self.orchestration_history = self.orchestration_history[-1000:]
            
            logger.success(
                f"✅ Orchestration {context.orchestration_id} completed: {result.status} "
                f"({result.overall_duration_s:.2f}s)"
            )
            return result
            
        finally:
            # Cleanup
            self.active_orchestrations.pop(context.orchestration_id, None)

    async def orchestrate_goal(
        self,
        goal: str,
        priority: float = 0.5,
        constraints: Optional[Dict[str, Any]] = None,
        dry_run: bool = False,
    ) -> OrchestrationResult:
        """
        Orchestrate high-level goal → implementation pipeline.
        
        This is the primary API for goal-driven orchestration (from MasterOrchestrator).
        
        Args:
            goal: High-level goal description
            priority: Goal priority (0.0-1.0)
            constraints: Optional constraints
            dry_run: If True, only plan without executing
            
        Returns:
            Orchestration result
        """
        context = OrchestrationContext(
            orchestration_id=str(uuid.uuid4()),
            mode=OrchestrationMode.GOAL_DRIVEN,
            goal=goal,
            parameters={"dry_run": dry_run},
            constraints=constraints or {},
            priority=priority,
        )
        
        return await self.orchestrate(context)

    async def orchestrate_workflow(
        self,
        workflow_id: str,
        steps: List[OrchestrationStep],
        correlation_id: Optional[str] = None,
    ) -> OrchestrationResult:
        """
        Orchestrate step-by-step workflow with capability checks and resilience.
        
        This is the primary API for workflow orchestration (from WorkflowOrchestrator).
        
        Args:
            workflow_id: Workflow identifier
            steps: List of workflow steps
            correlation_id: Optional correlation ID for tracking
            
        Returns:
            Orchestration result
        """
        context = OrchestrationContext(
            orchestration_id=workflow_id,
            mode=OrchestrationMode.WORKFLOW,
            steps=steps,
            correlation_id=correlation_id,
        )
        
        return await self.orchestrate(context)

    async def _orchestrate_goal_driven(
        self, context: OrchestrationContext
    ) -> OrchestrationResult:
        """
        Goal-driven orchestration: decompose → batch → implement → validate → deploy.
        
        Based on MasterOrchestrator's run_goal pipeline.
        """
        result = OrchestrationResult(
            orchestration_id=context.orchestration_id,
            mode=context.mode,
            status="success",
        )
        
        # Step 1: Decompose goal into tasks
        decompose_result = await self._execute_step(
            OrchestrationStep(
                step_id="decompose",
                action=self._decompose_goal,
                metadata={"goal": context.goal},
            ),
            context,
        )
        result.step_results.append(decompose_result)
        
        if decompose_result.status == StepStatus.FAILED:
            result.status = "failed"
            return result
        
        tasks = decompose_result.output or []
        
        # Step 2: Batch tasks (if applicable)
        if not context.parameters.get("dry_run", False):
            batch_result = await self._execute_step(
                OrchestrationStep(
                    step_id="batch",
                    action=self._batch_tasks,
                    metadata={"tasks": tasks},
                ),
                context,
            )
            result.step_results.append(batch_result)
        
        # Step 3: Implement tasks
        if not context.parameters.get("dry_run", False):
            impl_result = await self._execute_step(
                OrchestrationStep(
                    step_id="implement",
                    action=self._implement_tasks,
                    metadata={"tasks": tasks},
                ),
                context,
            )
            result.step_results.append(impl_result)
            
            if impl_result.status == StepStatus.FAILED:
                result.status = "partial"
        
        # Step 4: Validate implementation
        if not context.parameters.get("dry_run", False):
            validate_result = await self._execute_step(
                OrchestrationStep(
                    step_id="validate",
                    action=self._validate_implementation,
                    metadata={"tasks": tasks},
                ),
                context,
            )
            result.step_results.append(validate_result)
        
        # Store artifacts
        result.artifacts["tasks"] = tasks
        result.artifacts["quest_id"] = str(uuid.uuid4())
        
        return result

    async def _orchestrate_workflow(
        self, context: OrchestrationContext
    ) -> OrchestrationResult:
        """
        Workflow orchestration: execute steps with capability checks and resilience.
        
        Based on WorkflowOrchestrator's run_workflow.
        """
        result = OrchestrationResult(
            orchestration_id=context.orchestration_id,
            mode=context.mode,
            status="success",
        )
        
        for step in context.steps:
            # Check capabilities
            if step.required_capabilities:
                missing = await self._check_capabilities(step.required_capabilities)
                if missing:
                    logger.warning(
                        f"⚠️ Step {step.step_id} missing capabilities: {missing}"
                    )
                    if not step.continue_on_error:
                        result.status = "failed"
                        result.errors.append(f"Missing capabilities: {missing}")
                        break
            
            # Check dependencies
            if step.dependencies:
                if not self._check_dependencies_met(step.dependencies, result.step_results):
                    logger.warning(f"⚠️ Step {step.step_id} dependencies not met")
                    if not step.continue_on_error:
                        result.status = "failed"
                        result.errors.append(f"Dependencies not met: {step.dependencies}")
                        break
            
            # Execute step with resilience
            step_result = await self._execute_step_resilient(step, context)
            result.step_results.append(step_result)
            
            if step_result.status == StepStatus.FAILED and not step.continue_on_error:
                result.status = "failed"
                break
        
        return result

    async def _orchestrate_async_tasks(
        self, context: OrchestrationContext
    ) -> OrchestrationResult:
        """
        Async task orchestration: manage parallel/background tasks.
        
        Based on AsyncTaskOrchestrator capabilities.
        """
        result = OrchestrationResult(
            orchestration_id=context.orchestration_id,
            mode=context.mode,
            status="success",
        )
        
        # Execute all steps in parallel
        tasks = [
            self._execute_step_resilient(step, context)
            for step in context.steps
        ]
        
        step_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for step_result in step_results:
            if isinstance(step_result, Exception):
                result.status = "failed"
                result.errors.append(str(step_result))
            else:
                result.step_results.append(step_result)
        
        return result

    async def _orchestrate_domain_specific(
        self, context: OrchestrationContext
    ) -> OrchestrationResult:
        """
        Domain-specific orchestration (game automation, etc.).
        
        Based on GameOrchestrator and GameAutomationOrchestrator.
        """
        domain = context.parameters.get("domain", "generic")
        
        logger.info(f"🎮 Domain-specific orchestration: {domain}")
        
        # Delegate to domain handler
        if domain == "game":
            return await self._orchestrate_game(context)
        else:
            # Generic domain execution
            return await self._orchestrate_workflow(context)

    async def _orchestrate_game(
        self, context: OrchestrationContext
    ) -> OrchestrationResult:
        """Game-specific orchestration."""
        # Placeholder for game-specific logic
        result = OrchestrationResult(
            orchestration_id=context.orchestration_id,
            mode=context.mode,
            status="success",
        )
        
        # Execute game steps
        for step in context.steps:
            step_result = await self._execute_step(step, context)
            result.step_results.append(step_result)
        
        return result

    async def _execute_step(
        self, step: OrchestrationStep, context: OrchestrationContext
    ) -> StepResult:
        """Execute a single orchestration step."""
        logger.debug(f"▶️ Executing step: {step.step_id}")
        start_time = datetime.now()
        
        try:
            # Execute action
            output = await asyncio.wait_for(
                step.action(**step.metadata),
                timeout=step.timeout_s,
            )
            
            duration = (datetime.now() - start_time).total_seconds()
            return StepResult(
                step_id=step.step_id,
                status=StepStatus.COMPLETED,
                output=output,
                duration_s=duration,
            )
            
        except asyncio.TimeoutError:
            duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"⏱️ Step {step.step_id} timed out after {duration:.2f}s")
            return StepResult(
                step_id=step.step_id,
                status=StepStatus.FAILED,
                error="Timeout",
                duration_s=duration,
            )
            
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"❌ Step {step.step_id} failed: {e}")
            return StepResult(
                step_id=step.step_id,
                status=StepStatus.FAILED,
                error=str(e),
                duration_s=duration,
            )

    async def _execute_step_resilient(
        self, step: OrchestrationStep, context: OrchestrationContext
    ) -> StepResult:
        """Execute step with resilience patterns."""
        # Get or create circuit breaker
        cb_key = step.step_id
        if cb_key not in self.circuit_breakers:
            self.circuit_breakers[cb_key] = CircuitBreaker(name=cb_key)
        circuit_breaker = self.circuit_breakers[cb_key]
        
        # Check circuit breaker
        if not circuit_breaker.can_execute():
            logger.warning(f"⚡ Circuit breaker open for {step.step_id}")
            return StepResult(
                step_id=step.step_id,
                status=StepStatus.FAILED,
                error="Circuit breaker open",
            )
        
        # Get or create bulkhead
        bulkhead_key = "default"
        if bulkhead_key not in self.bulkheads:
            self.bulkheads[bulkhead_key] = Bulkhead(max_concurrency=10, name="default")
        bulkhead = self.bulkheads[bulkhead_key]
        
        # Execute with retry
        max_retries = (step.retry_policy or {}).get("max_retries", self.max_retries)
        for attempt in range(max_retries + 1):
            try:
                # Execute with bulkhead
                step_result = await bulkhead.execute(
                    self._execute_step(step, context)
                )
                
                if step_result.status == StepStatus.COMPLETED:
                    circuit_breaker.record_success()
                    return step_result
                
                # Failed, retry if allowed
                if attempt < max_retries:
                    logger.info(f"🔄 Retrying step {step.step_id} (attempt {attempt + 2})")
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    continue
                
                circuit_breaker.record_failure()
                step_result.retries = attempt
                return step_result
                
            except Exception as e:
                logger.error(f"❌ Step {step.step_id} attempt {attempt + 1} failed: {e}")
                if attempt < max_retries:
                    await asyncio.sleep(2 ** attempt)
                    continue
                
                circuit_breaker.record_failure()
                return StepResult(
                    step_id=step.step_id,
                    status=StepStatus.FAILED,
                    error=str(e),
                    retries=attempt,
                )

    async def _check_capabilities(self, required: List[str]) -> List[str]:
        """Check for missing required capabilities."""
        if not hasattr(self.hub, 'plugin_manager'):
            return required  # Can't check, assume missing
        
        missing = []
        for cap in required:
            if not self.hub.plugin_manager.capabilities.has_capability(cap):
                missing.append(cap)
        
        return missing

    def _check_dependencies_met(
        self, dependencies: List[str], step_results: List[StepResult]
    ) -> bool:
        """Check if step dependencies have been met."""
        completed = {r.step_id for r in step_results if r.status == StepStatus.COMPLETED}
        return all(dep in completed for dep in dependencies)

    # Placeholder implementations for goal-driven pipeline
    async def _decompose_goal(self, goal: str) -> List[Dict[str, Any]]:
        """Decompose high-level goal into tasks."""
        # TODO: Integrate with IntegrationEngine or similar
        logger.info(f"📋 Decomposing goal: {goal}")
        return [{"task_id": str(uuid.uuid4()), "description": goal}]

    async def _batch_tasks(self, tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Batch tasks for efficient execution."""
        logger.info(f"📦 Batching {len(tasks)} tasks")
        return {"batch_id": str(uuid.uuid4()), "task_count": len(tasks)}

    async def _implement_tasks(self, tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Implement tasks."""
        # TODO: Integrate with ImplementationEngine
        logger.info(f"🔨 Implementing {len(tasks)} tasks")
        return {"implemented": len(tasks)}

    async def _validate_implementation(self, tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Validate implementation."""
        logger.info(f"✅ Validating {len(tasks)} tasks")
        return {"validated": len(tasks), "passed": True}
