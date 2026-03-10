"""
Pipeline Manager - AAS-241

High-level manager that integrates the Pipeline State Machine with the existing
AAS infrastructure, providing a unified interface for pipeline orchestration.

Features:
- Integration with existing managers (BatchManager, MerlinManager)
- WebSocket real-time monitoring
- Event-driven architecture
- Plugin system for custom pipeline handlers
- Comprehensive logging and observability
"""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from loguru import logger

from core.pipeline_state_machine import (
    PipelineConfig,
    PipelineType,
    create_pipeline_state_machine,
)
from core.batch_manager import BatchManager
from core.merlin_manager import MerlinManager
from core.protocol_manager import ManagerProtocol
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)
from core.integrations.merlin_client import MerlinClient
from core.ws_manager import WebSocketManager


@dataclass
class PipelineTemplate:
    """Reusable pipeline template."""

    id: str
    name: str
    description: str
    pipeline_type: PipelineType
    default_config: Dict[str, Any]
    task_schema: Dict[str, Any]
    created_at: str
    updated_at: str


@dataclass
class PipelineExecution:
    """Pipeline execution record."""

    execution_id: str
    pipeline_id: str
    template_id: Optional[str]
    status: str
    start_time: str
    end_time: Optional[str]
    duration: Optional[float]
    task_count: int
    success_count: int
    error_count: int
    metrics: Dict[str, Any]
    config: Dict[str, Any]


class PipelineManager(ManagerProtocol, LifecycleStateMixin):  # type: ignore[misc]
    """
    High-level pipeline manager that orchestrates all pipeline operations.

    Integrates with:
    - PipelineStateMachine for state management
    - BatchManager for batch operations
    - MerlinManager for multi-model processing
    - WebSocketManager for real-time monitoring
    - Event system for notifications
    """

    def __init__(self, config, ws_manager: Optional[WebSocketManager] = None):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.config = config
        self.ws_manager = ws_manager

        # Initialize core components
        self.batch_manager = BatchManager(config, ws_manager)
        self.merlin_manager = MerlinManager()
        self.merlin_client = None

        # Initialize pipeline state machine
        self.pipeline_state_machine = None

        # Pipeline storage
        self.active_pipelines: Dict[str, Dict[str, Any]] = {}
        self.pipeline_templates: Dict[str, PipelineTemplate] = {}
        self.execution_history: List[PipelineExecution] = []

        # Event handlers
        self.event_handlers: Dict[str, List[Callable]] = {}

        # Monitoring
        self.metrics_cache: Dict[str, Any] = {}
        self.last_cleanup = datetime.now(timezone.utc)

        # Initialize system
        try:
            loop = asyncio.get_running_loop()
            asyncio.create_task(self._initialize())
        except RuntimeError:
            # No event loop running, skip async initialization
            pass
        
        self._transition_state(LifecycleState.RUNNING)
        logger.info("PipelineManager initialized")

    async def _initialize(self):
        """Initialize the pipeline manager."""
        try:
            # Initialize Merlin client if available
            if self.merlin_manager.status()["available"]:
                self.merlin_client = MerlinClient(self.config)
                await self.merlin_client.initialize()
                logger.info("Merlin client initialized")

            # Initialize pipeline state machine
            self.pipeline_state_machine = create_pipeline_state_machine(
                self.config, self.batch_manager, self.merlin_client
            )

            # Add state change callback
            self.pipeline_state_machine.add_state_change_callback(
                self._on_pipeline_state_change
            )

            # Load default templates
            await self._load_default_templates()

            # Load vision templates (if vision integration available)
            await self._load_vision_templates()

            # Start background tasks
            asyncio.create_task(self._background_monitoring())
            asyncio.create_task(self._periodic_cleanup())

            logger.success("PipelineManager initialization complete")

        except Exception as e:
            logger.error(f"PipelineManager initialization failed: {e}")

    async def create_pipeline_from_template(
        self,
        template_id: str,
        task_data: List[Dict[str, Any]],
        overrides: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Create a pipeline from a template."""
        if template_id not in self.pipeline_templates:
            raise ValueError(f"Template {template_id} not found")

        template = self.pipeline_templates[template_id]

        # Build config from template
        config_dict = template.default_config.copy()
        if overrides:
            config_dict.update(overrides)

        config = PipelineConfig(
            name=f"{template.name} - {datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
            description=template.description,
            pipeline_type=template.pipeline_type,
            **config_dict,
        )

        # Validate task data against schema
        await self._validate_task_data(task_data, template.task_schema)

        # Create pipeline
        pipeline_id = await self.pipeline_state_machine.create_pipeline(
            config, task_data
        )

        # Store pipeline metadata
        self.active_pipelines[pipeline_id] = {
            "pipeline_id": pipeline_id,
            "template_id": template_id,
            "template_name": template.name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "task_count": len(task_data),
            "config": asdict(config),
        }

        # Broadcast creation event
        await self._broadcast_event(
            "PIPELINE_CREATED",
            {
                "pipeline_id": pipeline_id,
                "template_id": template_id,
                "template_name": template.name,
                "task_count": len(task_data),
            },
        )

        logger.info(f"Created pipeline {pipeline_id} from template {template_id}")
        return pipeline_id

    async def create_custom_pipeline(
        self,
        name: str,
        pipeline_type: PipelineType,
        task_data: List[Dict[str, Any]],
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Create a custom pipeline."""
        config = PipelineConfig(
            name=name, pipeline_type=pipeline_type, **(config_overrides or {})
        )

        pipeline_id = await self.pipeline_state_machine.create_pipeline(
            config, task_data
        )

        # Store pipeline metadata
        self.active_pipelines[pipeline_id] = {
            "pipeline_id": pipeline_id,
            "template_id": None,
            "template_name": "Custom",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "task_count": len(task_data),
            "config": asdict(config),
        }

        # Broadcast creation event
        await self._broadcast_event(
            "PIPELINE_CREATED",
            {
                "pipeline_id": pipeline_id,
                "name": name,
                "type": pipeline_type.name,
                "task_count": len(task_data),
            },
        )

        logger.info(f"Created custom pipeline {pipeline_id}: {name}")
        return pipeline_id

    async def execute_pipeline(self, pipeline_id: str) -> Dict[str, Any]:
        """Execute a pipeline and track the execution."""
        if pipeline_id not in self.active_pipelines:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        pipeline_info = self.active_pipelines[pipeline_id]

        # Create execution record
        execution = PipelineExecution(
            execution_id=str(uuid.uuid4()),
            pipeline_id=pipeline_id,
            template_id=pipeline_info.get("template_id"),
            status="running",
            start_time=datetime.now(timezone.utc).isoformat(),
            end_time=None,
            duration=None,
            task_count=pipeline_info["task_count"],
            success_count=0,
            error_count=0,
            metrics={},
            config=pipeline_info["config"],
        )

        # Start execution
        start_time = datetime.now(timezone.utc)

        try:
            # Broadcast start event
            await self._broadcast_event(
                "PIPELINE_STARTED",
                {"pipeline_id": pipeline_id, "execution_id": execution.execution_id},
            )

            # Execute pipeline
            result = await self.pipeline_state_machine.execute_pipeline(pipeline_id)

            # Update execution record
            end_time = datetime.now(timezone.utc)
            execution.end_time = end_time.isoformat()
            execution.duration = (end_time - start_time).total_seconds()
            execution.status = result["status"]
            execution.metrics = result.get("metrics", {})
            execution.success_count = execution.metrics.get("tasks_completed", 0)
            execution.error_count = execution.metrics.get("error_count", 0)

            # Store execution
            self.execution_history.append(execution)

            # Broadcast completion event
            await self._broadcast_event(
                "PIPELINE_COMPLETED",
                {
                    "pipeline_id": pipeline_id,
                    "execution_id": execution.execution_id,
                    "status": result["status"],
                    "duration": execution.duration,
                    "success_count": execution.success_count,
                    "error_count": execution.error_count,
                },
            )

            logger.success(f"Pipeline {pipeline_id} execution completed")
            return result

        except Exception as e:
            # Update execution record with error
            end_time = datetime.now(timezone.utc)
            execution.end_time = end_time.isoformat()
            execution.duration = (end_time - start_time).total_seconds()
            execution.status = "failed"
            execution.error_count = 1
            execution.metrics["error"] = str(e)

            # Store execution
            self.execution_history.append(execution)

            # Broadcast error event
            await self._broadcast_event(
                "PIPELINE_FAILED",
                {
                    "pipeline_id": pipeline_id,
                    "execution_id": execution.execution_id,
                    "error": str(e),
                },
            )

            logger.error(f"Pipeline {pipeline_id} execution failed: {e}")
            raise

    async def cancel_pipeline(self, pipeline_id: str) -> bool:
        """Cancel a running pipeline."""
        try:
            success = await self.pipeline_state_machine.cancel_pipeline(pipeline_id)

            if success:
                # Broadcast cancellation event
                await self._broadcast_event(
                    "PIPELINE_CANCELLED", {"pipeline_id": pipeline_id}
                )

                logger.info(f"Pipeline {pipeline_id} cancelled")

            return success

        except Exception as e:
            logger.error(f"Failed to cancel pipeline {pipeline_id}: {e}")
            return False

    def get_pipeline_status(self, pipeline_id: str) -> Optional[Dict[str, Any]]:
        """Get comprehensive pipeline status."""
        # Get state machine status
        sm_status = self.pipeline_state_machine.get_pipeline_status(pipeline_id)
        if not sm_status:
            return None

        # Add manager metadata
        pipeline_info = self.active_pipelines.get(pipeline_id, {})

        return {
            **sm_status,
            "manager_info": pipeline_info,
            "execution_history": [
                asdict(exec)
                for exec in self.execution_history
                if exec.pipeline_id == pipeline_id
            ],
        }

    def get_all_pipelines_status(self) -> List[Dict[str, Any]]:
        """Get status of all pipelines."""
        return [
            self.get_pipeline_status(pipeline_id)
            for pipeline_id in self.active_pipelines
        ]

    async def create_template(
        self,
        name: str,
        description: str,
        pipeline_type: PipelineType,
        default_config: Dict[str, Any],
        task_schema: Dict[str, Any],
    ) -> str:
        """Create a pipeline template."""
        template_id = str(uuid.uuid4())

        template = PipelineTemplate(
            id=template_id,
            name=name,
            description=description,
            pipeline_type=pipeline_type,
            default_config=default_config,
            task_schema=task_schema,
            created_at=datetime.now(timezone.utc).isoformat(),
            updated_at=datetime.now(timezone.utc).isoformat(),
        )

        self.pipeline_templates[template_id] = template

        # Broadcast template creation event
        await self._broadcast_event(
            "TEMPLATE_CREATED",
            {"template_id": template_id, "name": name, "type": pipeline_type.name},
        )

        logger.info(f"Created template {template_id}: {name}")
        return template_id

    def get_templates(self) -> List[Dict[str, Any]]:
        """Get all pipeline templates."""
        return [asdict(template) for template in self.pipeline_templates.values()]

    def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific template."""
        if template_id not in self.pipeline_templates:
            return None
        return asdict(self.pipeline_templates[template_id])

    def get_execution_history(
        self, pipeline_id: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get pipeline execution history."""
        history = self.execution_history

        if pipeline_id:
            history = [exec for exec in history if exec.pipeline_id == pipeline_id]

        # Sort by start time (most recent first)
        history.sort(key=lambda x: x.start_time, reverse=True)

        # Limit results
        history = history[:limit]

        return [asdict(exec) for exec in history]

    def get_metrics(self) -> Dict[str, Any]:
        """Get comprehensive pipeline metrics."""
        # Calculate metrics from execution history
        total_executions = len(self.execution_history)
        completed_executions = len(
            [exec for exec in self.execution_history if exec.status == "completed"]
        )
        failed_executions = len(
            [exec for exec in self.execution_history if exec.status == "failed"]
        )

        # Calculate average duration
        completed_with_duration = [
            exec
            for exec in self.execution_history
            if exec.status == "completed" and exec.duration
        ]
        avg_duration = (
            sum(exec.duration for exec in completed_with_duration)
            / len(completed_with_duration)
            if completed_with_duration
            else 0
        )

        # Calculate success rate
        success_rate = (
            (completed_executions / total_executions * 100)
            if total_executions > 0
            else 0
        )

        # Get active pipeline count
        active_count = len(self.active_pipelines)

        # Get template count
        template_count = len(self.pipeline_templates)

        return {
            "total_executions": total_executions,
            "completed_executions": completed_executions,
            "failed_executions": failed_executions,
            "success_rate": round(success_rate, 2),
            "average_duration": round(avg_duration, 2),
            "active_pipelines": active_count,
            "template_count": template_count,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

    async def _on_pipeline_state_change(
        self, pipeline_id: str, old_state, new_state, error: Optional[str]
    ):
        """Handle pipeline state changes."""
        # Broadcast state change event
        await self._broadcast_event(
            "PIPELINE_STATE_CHANGED",
            {
                "pipeline_id": pipeline_id,
                "old_state": old_state.name,
                "new_state": new_state.name,
                "error": error,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        # Call custom event handlers
        if "state_change" in self.event_handlers:
            for handler in self.event_handlers["state_change"]:
                try:
                    await handler(pipeline_id, old_state, new_state, error)
                except Exception as e:
                    logger.error(f"State change handler failed: {e}")

    async def _validate_task_data(
        self, task_data: List[Dict[str, Any]], schema: Dict[str, Any]
    ):
        """Validate task data against schema."""
        # Basic validation - can be extended with JSON Schema validation
        required_fields = schema.get("required", [])

        for i, task in enumerate(task_data):
            for field in required_fields:
                if field not in task:
                    raise ValueError(f"Task {i} missing required field: {field}")

    async def _load_default_templates(self):
        """Load default pipeline templates."""
        # Batch processing template
        await self.create_template(
            name="Standard Batch Processing",
            description="Standard batch processing with OpenAI API",
            pipeline_type=PipelineType.BATCH,
            default_config={
                "batch_size": 100,
                "max_retries": 3,
                "timeout_seconds": 3600,
                "enable_merlin": False,
                "priority": "normal",
            },
            task_schema={
                "required": ["id", "prompt"],
                "properties": {"id": {"type": "string"}, "prompt": {"type": "string"}},
            },
        )

        # Parallel processing template
        await self.create_template(
            name="Merlin Parallel Processing",
            description="Multi-model parallel processing with Merlin",
            pipeline_type=PipelineType.PARALLEL,
            default_config={
                "enable_merlin": True,
                "enable_parallel": True,
                "merlin_strategy": "voting",
                "max_retries": 2,
                "timeout_seconds": 1800,
                "priority": "high",
            },
            task_schema={
                "required": ["id", "prompt"],
                "properties": {"id": {"type": "string"}, "prompt": {"type": "string"}},
            },
        )

        # Streaming template
        await self.create_template(
            name="Merlin Streaming Processing",
            description="Real-time streaming processing with Merlin",
            pipeline_type=PipelineType.STREAMING,
            default_config={
                "enable_merlin": True,
                "enable_streaming": True,
                "max_retries": 1,
                "timeout_seconds": 900,
                "priority": "urgent",
            },
            task_schema={
                "required": ["id", "prompt"],
                "properties": {"id": {"type": "string"}, "prompt": {"type": "string"}},
            },
        )

        logger.info("Default pipeline templates loaded")

    async def _load_vision_templates(self):
        """Load vision analysis pipeline templates."""
        try:
            # Vision Batch Analysis Template
            await self.create_template(
                name="Vision Analysis Batch",
                description="Batch process images through multi-modal analysis pipeline",
                pipeline_type=PipelineType.BATCH,
                default_config={
                    "batch_size": 10,
                    "timeout_per_image": 30,
                    "cache_features": True,
                    "analysis_types": ["CLASSIFICATION", "OCR", "OBJECT_RECOGNITION"],
                    "enable_ensemble": False,
                    "confidence_threshold": 0.7,
                },
                task_schema={
                    "required": ["image_path"],
                    "properties": {
                        "image_path": {
                            "type": "string",
                            "description": "Path to image file",
                        },
                        "analysis_types": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Types of analysis to perform",
                        },
                    },
                },
            )

            # Vision Ensemble Analysis Template
            await self.create_template(
                name="Vision Analysis Ensemble",
                description="Multi-model consensus vision analysis with Merlin",
                pipeline_type=PipelineType.PARALLEL,
                default_config={
                    "batch_size": 5,
                    "timeout_per_image": 60,
                    "enable_ensemble": True,
                    "ensemble_strategy": "consensus",
                    "confidence_threshold": 0.85,
                },
                task_schema={
                    "required": ["image_path"],
                    "properties": {
                        "image_path": {"type": "string"},
                    },
                },
            )

            # Vision Streaming Pipeline Template
            await self.create_template(
                name="Vision Stream Analysis",
                description="Real-time streaming vision analysis from webcam or video",
                pipeline_type=PipelineType.STREAMING,
                default_config={
                    "stream_source": "webcam://0",
                    "analysis_interval_ms": 500,
                    "buffer_size": 30,
                    "output_channel": "websocket://vision-stream",
                },
                task_schema={
                    "required": ["stream_source"],
                    "properties": {
                        "stream_source": {"type": "string"},
                    },
                },
            )

            # Document Processing Template
            await self.create_template(
                name="Document Processing",
                description="High-accuracy document OCR and table extraction",
                pipeline_type=PipelineType.BATCH,
                default_config={
                    "batch_size": 5,
                    "timeout_per_document": 120,
                    "enable_ensemble": True,
                    "validation_confidence_threshold": 0.85,
                },
                task_schema={
                    "required": ["document_path"],
                    "properties": {
                        "document_path": {"type": "string"},
                    },
                },
            )

            logger.info("✅ Vision pipeline templates loaded")
        except Exception as e:
            logger.warning(f"Failed to load vision templates: {e}")

    async def _broadcast_event(self, event_type: str, data: Dict[str, Any]):
        """Broadcast event via WebSocket."""
        if not self.ws_manager:
            return

        event = {
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }

        try:
            await self.ws_manager.broadcast(event)
        except Exception as e:
            logger.error(f"Failed to broadcast event {event_type}: {e}")

    async def _background_monitoring(self):
        """Background monitoring task."""
        while True:
            try:
                # Update metrics cache
                self.metrics_cache = self.get_metrics()

                # Check for stuck pipelines
                await self._check_stuck_pipelines()

                # Sleep for 30 seconds
                await asyncio.sleep(30)

            except Exception as e:
                logger.error(f"Background monitoring error: {e}")
                await asyncio.sleep(60)

    async def _check_stuck_pipelines(self):
        """Check for pipelines that are stuck."""
        current_time = datetime.now(timezone.utc)

        for pipeline_id, pipeline_info in self.active_pipelines.items():
            created_at = datetime.fromisoformat(pipeline_info["created_at"])

            # Check if pipeline has been running for more than 2 hours
            if (current_time - created_at).total_seconds() > 7200:
                status = self.pipeline_state_machine.get_pipeline_status(pipeline_id)

                if status and status["state"] in [
                    "PROCESSING",
                    "STREAMING",
                    "PARALLEL_PROCESSING",
                ]:
                    logger.warning(f"Pipeline {pipeline_id} appears to be stuck")

                    # Broadcast warning event
                    await self._broadcast_event(
                        "PIPELINE_STUCK",
                        {
                            "pipeline_id": pipeline_id,
                            "state": status["state"],
                            "duration": (current_time - created_at).total_seconds(),
                        },
                    )

    async def _periodic_cleanup(self):
        """Periodic cleanup task."""
        while True:
            try:
                current_time = datetime.now(timezone.utc)

                # Clean up old execution history (keep last 1000)
                if len(self.execution_history) > 1000:
                    self.execution_history = self.execution_history[-1000:]

                # Clean up completed pipelines from active list
                completed_pipeline_ids = []
                for pipeline_id in self.active_pipelines:
                    status = self.pipeline_state_machine.get_pipeline_status(
                        pipeline_id
                    )
                    if status and status["state"] in [
                        "COMPLETED",
                        "FAILED",
                        "CANCELLED",
                    ]:
                        completed_pipeline_ids.append(pipeline_id)

                # Remove completed pipelines that are older than 1 hour
                for pipeline_id in completed_pipeline_ids:
                    pipeline_info = self.active_pipelines[pipeline_id]
                    created_at = datetime.fromisoformat(pipeline_info["created_at"])

                    if (current_time - created_at).total_seconds() > 3600:
                        del self.active_pipelines[pipeline_id]
                        logger.info(f"Cleaned up pipeline {pipeline_id}")

                self.last_cleanup = current_time

                # Sleep for 1 hour
                await asyncio.sleep(3600)

            except Exception as e:
                logger.error(f"Periodic cleanup error: {e}")
                await asyncio.sleep(3600)

    def add_event_handler(self, event_type: str, handler: Callable):
        """Add custom event handler."""
        if event_type not in self.event_handlers:
            self.event_handlers[event_type] = []

        self.event_handlers[event_type].append(handler)
        logger.info(f"Added event handler for {event_type}")

    # ===== Protocol Implementation =====

    def get_status(self) -> dict:
        """Return PipelineManager status with health protocol."""
        active_count = len(self.active_pipelines)
        template_count = len(self.pipeline_templates)
        execution_count = len(self.execution_history)
        merlin_available = self.merlin_client is not None
        
        # Determine health based on state
        if self.pipeline_state_machine is None:
            health_status = HealthStatus.UNHEALTHY
        elif active_count == 0 and execution_count == 0:
            health_status = HealthStatus.DEGRADED
        else:
            health_status = HealthStatus.HEALTHY
        
        payload = (
            StatusPayloadBuilder("PipelineManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("active_pipelines", active_count)
            .with_metric("total_templates", template_count)
            .with_metric("total_executions", execution_count)
            .with_config("merlin_available", merlin_available)
            .with_config("last_cleanup", self.last_cleanup.isoformat())
            .build()
        )
        
        # Preserve legacy keys
        payload.update({
            "type": "PipelineManager",
            "version": "1.1",
            "active_pipelines": active_count,
            "total_templates": template_count,
            "total_executions": execution_count,
            "merlin_available": merlin_available,
            "last_cleanup": self.last_cleanup.isoformat(),
        })
        return payload
    
    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for PipelineManager."""
        state_machine_ok = self.pipeline_state_machine is not None
        batch_manager_ok = self.batch_manager is not None
        is_healthy = state_machine_ok and batch_manager_ok
        
        return (
            HealthCheckResult(
                status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
                is_healthy=is_healthy,
                message="PipelineManager operational" if is_healthy else "PipelineManager unhealthy"
            )
            .add_check("state_machine", state_machine_ok)
            .add_check("batch_manager", batch_manager_ok)
            .add_check("active_pipelines_valid", isinstance(self.active_pipelines, dict))
        )

    def validate(self) -> bool:
        """Validate PipelineManager state."""
        return (
            self.pipeline_state_machine is not None
            and self.batch_manager is not None
            and isinstance(self.active_pipelines, dict)
        )


# Factory function
def create_pipeline_manager(
    config, ws_manager: Optional[WebSocketManager] = None
) -> PipelineManager:
    """Create and initialize a pipeline manager."""
    return PipelineManager(config, ws_manager)
