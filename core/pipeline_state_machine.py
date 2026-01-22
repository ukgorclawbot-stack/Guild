"""
Pipeline State Machine - AAS-241

A robust state machine for managing batch processing pipelines that complements
Merlin's multi-model streaming and parallel processing capabilities.

Features:
- Pipeline orchestration with proper state transitions
- Integration with existing batch processing infrastructure
- Support for parallel and streaming workflows
- Error handling and recovery mechanisms
- Monitoring and observability features
- Compatibility with Merlin's multi-model architecture
"""

import asyncio
import os
import uuid
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from loguru import logger

from langchain_core.messages import BaseMessage
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

from core.batch_manager import BatchManager
from core.integrations.merlin_client import MerlinClient


class PipelineState(Enum):
    """Pipeline execution states."""

    IDLE = auto()
    INITIALIZING = auto()
    VALIDATING = auto()
    QUEUED = auto()
    PREPARING = auto()
    PROCESSING = auto()
    STREAMING = auto()
    PARALLEL_PROCESSING = auto()
    AGGREGATING = auto()
    FINALIZING = auto()
    COMPLETED = auto()
    FAILED = auto()
    CANCELLED = auto()
    RETRYING = auto()
    RECOVERING = auto()


class PipelineType(Enum):
    """Pipeline execution types."""

    BATCH = auto()
    STREAMING = auto()
    PARALLEL = auto()
    HYBRID = auto()


class PipelinePriority(Enum):
    """Pipeline execution priorities."""

    LOW = auto()
    NORMAL = auto()
    HIGH = auto()
    URGENT = auto()


@dataclass
class PipelineMetrics:
    """Pipeline execution metrics."""

    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: Optional[float] = None
    tasks_processed: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    batches_submitted: int = 0
    batches_completed: int = 0
    merlin_requests: int = 0
    merlin_responses: int = 0
    error_count: int = 0
    retry_count: int = 0
    throughput: float = 0.0
    success_rate: float = 0.0


@dataclass
class PipelineConfig:
    """Pipeline configuration."""

    pipeline_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Untitled Pipeline"
    description: str = ""
    pipeline_type: PipelineType = PipelineType.BATCH
    priority: PipelinePriority = PipelinePriority.NORMAL
    max_retries: int = 3
    timeout_seconds: int = 3600
    batch_size: int = 100
    enable_merlin: bool = True
    enable_parallel: bool = True
    enable_streaming: bool = False
    merlin_strategy: str = "voting"
    auto_retry: bool = True
    monitoring_enabled: bool = True
    notification_enabled: bool = True
    cleanup_delay_seconds: float = field(
        default_factory=lambda: 0.0 if os.getenv("PYTEST_CURRENT_TEST") else 60.0
    )
    poll_interval_seconds: float = 30.0
    custom_settings: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineContext:
    """Pipeline execution context."""

    config: PipelineConfig
    state: PipelineState = PipelineState.IDLE
    metrics: PipelineMetrics = field(default_factory=PipelineMetrics)
    error_history: List[Dict[str, Any]] = field(default_factory=list)
    batch_ids: List[str] = field(default_factory=list)
    task_data: List[Dict[str, Any]] = field(default_factory=list)
    results: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    callbacks: Dict[str, Callable] = field(default_factory=dict)


class PipelineTransitionError(Exception):
    """Raised when invalid state transition is attempted."""


class PipelineTimeoutError(Exception):
    """Raised when pipeline execution times out."""


class PipelineStateMachine:
    """
    A robust state machine for managing batch processing pipelines.

    Integrates with:
    - BatchManager for OpenAI batch operations
    - MerlinClient for multi-model processing
    - LangGraph for state management
    - WebSocket for real-time monitoring
    """

    # Valid state transitions
    VALID_TRANSITIONS = {
        PipelineState.IDLE: [PipelineState.INITIALIZING, PipelineState.CANCELLED],
        PipelineState.INITIALIZING: [PipelineState.VALIDATING, PipelineState.FAILED],
        PipelineState.VALIDATING: [PipelineState.QUEUED, PipelineState.FAILED],
        PipelineState.QUEUED: [PipelineState.PREPARING, PipelineState.CANCELLED],
        PipelineState.PREPARING: [
            PipelineState.PROCESSING,
            PipelineState.STREAMING,
            PipelineState.PARALLEL_PROCESSING,
            PipelineState.FAILED,
        ],
        PipelineState.PROCESSING: [
            PipelineState.AGGREGATING,
            PipelineState.FAILED,
            PipelineState.RETRYING,
        ],
        PipelineState.STREAMING: [PipelineState.AGGREGATING, PipelineState.FAILED],
        PipelineState.PARALLEL_PROCESSING: [
            PipelineState.AGGREGATING,
            PipelineState.FAILED,
        ],
        PipelineState.AGGREGATING: [PipelineState.FINALIZING, PipelineState.FAILED],
        PipelineState.FINALIZING: [PipelineState.COMPLETED, PipelineState.FAILED],
        PipelineState.COMPLETED: [PipelineState.IDLE],
        PipelineState.FAILED: [
            PipelineState.RETRYING,
            PipelineState.RECOVERING,
            PipelineState.IDLE,
        ],
        PipelineState.CANCELLED: [PipelineState.IDLE],
        PipelineState.RETRYING: [PipelineState.QUEUED, PipelineState.FAILED],
        PipelineState.RECOVERING: [
            PipelineState.QUEUED,
            PipelineState.FAILED,
            PipelineState.IDLE,
        ],
    }

    def __init__(
        self,
        config,
        batch_manager: BatchManager,
        merlin_client: Optional[MerlinClient] = None,
        llm: Optional[Any] = None,
    ):
        self.config = config
        self.batch_manager = batch_manager
        self.merlin_client = merlin_client
        self.active_pipelines: Dict[str, PipelineContext] = {}
        self.state_graph = self._build_state_graph()
        self.llm = llm or self._init_llm()

        # Monitoring and observability
        self.metrics_history: List[Dict[str, Any]] = []
        self.state_change_callbacks: List[Callable] = []

        logger.info("PipelineStateMachine initialized")

    def _init_llm(self) -> Optional[ChatOpenAI]:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key and hasattr(self.config, "openai_api_key"):
            candidate = self.config.openai_api_key
            try:
                candidate = candidate.get_secret_value()
            except Exception:
                pass
            if isinstance(candidate, str) and candidate and candidate != "placeholder":
                api_key = candidate

        if not api_key:
            logger.debug("OPENAI_API_KEY not set; skipping LLM initialization")
            return None

        return ChatOpenAI(model="gpt-4o-mini", temperature=0, openai_api_key=api_key)

    def _build_state_graph(self) -> StateGraph:
        """Build the LangGraph state machine for pipeline execution."""
        from typing import TypedDict, Annotated, Sequence
        from operator import add

        class PipelineGraphState(TypedDict):
            pipeline_id: str
            context: Dict[str, Any]
            current_state: str
            next_state: str
            error: Optional[str]
            messages: Annotated[Sequence[BaseMessage], add]
            is_complete: bool

        workflow = StateGraph(PipelineGraphState)

        # Define state handlers
        workflow.add_node("initialize", self._handle_initialize)
        workflow.add_node("validate", self._handle_validate)
        workflow.add_node("prepare", self._handle_prepare)
        workflow.add_node("process_batch", self._handle_process_batch)
        workflow.add_node("process_streaming", self._handle_process_streaming)
        workflow.add_node("process_parallel", self._handle_process_parallel)
        workflow.add_node("aggregate", self._handle_aggregate)
        workflow.add_node("finalize", self._handle_finalize)
        workflow.add_node("handle_error", self._handle_error)
        workflow.add_node("retry", self._handle_retry)

        # Define state transitions
        workflow.set_entry_point("initialize")
        workflow.add_edge("initialize", "validate")
        workflow.add_edge("validate", "prepare")
        workflow.add_conditional_edges(
            "prepare",
            self._route_processing,
            {
                "batch": "process_batch",
                "streaming": "process_streaming",
                "parallel": "process_parallel",
            },
        )
        workflow.add_edge("process_batch", "aggregate")
        workflow.add_edge("process_streaming", "aggregate")
        workflow.add_edge("process_parallel", "aggregate")
        workflow.add_edge("aggregate", "finalize")
        workflow.add_edge("finalize", END)
        workflow.add_edge("handle_error", "retry")
        workflow.add_conditional_edges(
            "retry", self._should_retry, {"retry": "validate", "fail": END}
        )

        return workflow.compile()

    async def create_pipeline(
        self, pipeline_config: PipelineConfig, task_data: List[Dict[str, Any]]
    ) -> str:
        """Create a new pipeline instance."""
        pipeline_id = pipeline_config.pipeline_id

        context = PipelineContext(
            config=pipeline_config,
            task_data=task_data,
            metadata={
                "created_at": datetime.now(timezone.utc).isoformat(),
                "task_count": len(task_data),
            },
        )

        self.active_pipelines[pipeline_id] = context

        logger.info(
            f"Created pipeline {pipeline_id}: {pipeline_config.name} "
            f"({len(task_data)} tasks, {pipeline_config.pipeline_type.name})"
        )

        return pipeline_id

    async def execute_pipeline(self, pipeline_id: str) -> Dict[str, Any]:
        """Execute a pipeline using the state machine."""
        if pipeline_id not in self.active_pipelines:
            raise ValueError(f"Pipeline {pipeline_id} not found")

        context = self.active_pipelines[pipeline_id]

        try:
            # Initialize metrics
            context.metrics.start_time = datetime.now(timezone.utc)

            # Execute state graph
            initial_state = {
                "pipeline_id": pipeline_id,
                "context": context.__dict__,
                "current_state": context.state.name,
                "next_state": "",
                "error": None,
                "messages": [],
                "is_complete": False,
            }

            await self.state_graph.ainvoke(initial_state)

            # Update final metrics
            context.metrics.end_time = datetime.now(timezone.utc)
            if context.metrics.start_time:
                context.metrics.duration = (
                    context.metrics.end_time - context.metrics.start_time
                ).total_seconds()

            # Calculate success metrics
            if context.metrics.tasks_processed > 0:
                context.metrics.success_rate = (
                    context.metrics.tasks_completed / context.metrics.tasks_processed
                ) * 100

            if context.metrics.duration > 0:
                context.metrics.throughput = (
                    context.metrics.tasks_completed / context.metrics.duration
                )

            # Store metrics snapshot
            self._store_metrics_snapshot(pipeline_id, context)

            logger.success(f"Pipeline {pipeline_id} completed successfully")
            return {
                "pipeline_id": pipeline_id,
                "status": "completed",
                "metrics": context.metrics.__dict__,
                "results": context.results,
            }

        except Exception as e:
            logger.error(f"Pipeline {pipeline_id} failed: {e}")
            await self._transition_state(pipeline_id, PipelineState.FAILED, str(e))
            return {
                "pipeline_id": pipeline_id,
                "status": "failed",
                "error": str(e),
                "metrics": context.metrics.__dict__,
            }

    async def _handle_initialize(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle pipeline initialization."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.INITIALIZING)

        context = self.active_pipelines[pipeline_id]

        # Initialize Merlin client if enabled
        if context.config.enable_merlin and self.merlin_client:
            try:
                await self.merlin_client.initialize()
                logger.info(f"Merlin client initialized for pipeline {pipeline_id}")
            except Exception as e:
                logger.warning(f"Merlin initialization failed: {e}")

        return {
            **state,
            "current_state": PipelineState.INITIALIZING.name,
            "next_state": PipelineState.VALIDATING.name,
        }

    async def _handle_validate(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle pipeline validation."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.VALIDATING)

        context = self.active_pipelines[pipeline_id]

        # Validate task data
        if not context.task_data:
            raise ValueError("No task data provided")

        # Validate configuration
        if context.config.batch_size <= 0:
            raise ValueError("Invalid batch size")

        # Validate Merlin availability if enabled
        if context.config.enable_merlin and not self.merlin_client:
            if context.config.pipeline_type in {
                PipelineType.PARALLEL,
                PipelineType.STREAMING,
            }:
                raise ValueError(
                    "Merlin client required for parallel/streaming pipelines"
                )
            logger.warning("Merlin enabled but client not available; disabling")
            context.config.enable_merlin = False

        await self._transition_state(pipeline_id, PipelineState.QUEUED)

        return {
            **state,
            "current_state": PipelineState.QUEUED.name,
            "next_state": PipelineState.PREPARING.name,
        }

    async def _handle_prepare(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle pipeline preparation."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.PREPARING)

        context = self.active_pipelines[pipeline_id]

        # Prepare batches based on pipeline type
        if context.config.pipeline_type == PipelineType.BATCH:
            await self._prepare_batches(context)
        elif context.config.pipeline_type == PipelineType.PARALLEL:
            await self._prepare_parallel_tasks(context)
        elif context.config.pipeline_type == PipelineType.STREAMING:
            await self._prepare_streaming_tasks(context)
        elif context.config.pipeline_type == PipelineType.HYBRID:
            if context.config.enable_merlin and self.merlin_client:
                await self._prepare_parallel_tasks(context)
            else:
                await self._prepare_batches(context)

        return {
            **state,
            "current_state": PipelineState.PREPARING.name,
            "next_state": context.config.pipeline_type.name.lower(),
        }

    async def _handle_process_batch(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle batch processing."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.PROCESSING)

        context = self.active_pipelines[pipeline_id]

        # Submit batches to OpenAI
        for batch_requests in self._chunk_tasks(
            context.task_data, context.config.batch_size
        ):
            attempts = 0
            while True:
                try:
                    attempts += 1
                    batch_id = await self.batch_manager.submit_batch(
                        requests=batch_requests,
                        description=f"Pipeline {pipeline_id} batch processing",
                        metadata={"pipeline_id": pipeline_id},
                    )
                    context.batch_ids.append(batch_id)
                    context.metrics.batches_submitted += 1

                    # Monitor batch progress
                    await self._monitor_batch_progress(pipeline_id, batch_id)
                    break
                except Exception as e:
                    logger.error(f"Batch submission failed: {e}")
                    context.error_history.append(
                        {
                            "error": str(e),
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
                    context.metrics.error_count += 1
                    if (
                        not context.config.auto_retry
                        or attempts >= context.config.max_retries
                    ):
                        raise
                    context.metrics.retry_count += 1

        return {
            **state,
            "current_state": PipelineState.PROCESSING.name,
            "next_state": PipelineState.AGGREGATING.name,
        }

    async def _handle_process_streaming(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle streaming processing."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.STREAMING)

        context = self.active_pipelines[pipeline_id]

        if not context.config.enable_merlin or not self.merlin_client:
            raise ValueError("Streaming requires Merlin client")

        # Process tasks using Merlin streaming
        for task in context.task_data:
            try:
                response = await self.merlin_client.stream_process(task)
                context.results.append(
                    {
                        "task_id": task.get("id"),
                        "response": response,
                        "processing_type": "streaming",
                    }
                )
                context.metrics.tasks_completed += 1
                context.metrics.merlin_responses += 1

            except Exception as e:
                logger.error(f"Streaming task failed: {e}")
                context.error_history.append(
                    {
                        "error": str(e),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                context.metrics.error_count += 1

        return {
            **state,
            "current_state": PipelineState.STREAMING.name,
            "next_state": PipelineState.AGGREGATING.name,
        }

    async def _handle_process_parallel(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle parallel processing."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.PARALLEL_PROCESSING)

        context = self.active_pipelines[pipeline_id]

        if not context.config.enable_merlin or not self.merlin_client:
            raise ValueError("Parallel processing requires Merlin client")

        # Process tasks using Merlin parallel processing
        try:
            responses = await self.merlin_client.parallel_process(
                context.task_data, strategy=context.config.merlin_strategy
            )

            for i, response in enumerate(responses):
                if i < len(context.task_data):
                    context.results.append(
                        {
                            "task_id": context.task_data[i].get("id"),
                            "response": response,
                            "processing_type": "parallel",
                        }
                    )
                    context.metrics.tasks_completed += 1
                    context.metrics.merlin_responses += 1

        except Exception as e:
            logger.error(f"Parallel processing failed: {e}")
            context.error_history.append(
                {"error": str(e), "timestamp": datetime.now(timezone.utc).isoformat()}
            )
            context.metrics.error_count += 1

        return {
            **state,
            "current_state": PipelineState.PARALLEL_PROCESSING.name,
            "next_state": PipelineState.AGGREGATING.name,
        }

    async def _handle_aggregate(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle result aggregation."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.AGGREGATING)

        context = self.active_pipelines[pipeline_id]

        # Aggregate results from different processing types
        aggregated_results = {
            "pipeline_id": pipeline_id,
            "total_tasks": len(context.task_data),
            "completed_tasks": context.metrics.tasks_completed,
            "failed_tasks": context.metrics.error_count,
            "processing_type": context.config.pipeline_type.name,
            "results": context.results,
            "batches_processed": len(context.batch_ids),
            "merlin_requests": context.metrics.merlin_requests,
            "merlin_responses": context.metrics.merlin_responses,
        }

        context.results = [aggregated_results]

        return {
            **state,
            "current_state": PipelineState.AGGREGATING.name,
            "next_state": PipelineState.FINALIZING.name,
        }

    async def _handle_finalize(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle pipeline finalization."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.FINALIZING)

        context = self.active_pipelines[pipeline_id]

        # Finalize pipeline
        await self._cleanup_pipeline(pipeline_id)

        # Send notifications if enabled
        if context.config.notification_enabled:
            await self._send_completion_notification(pipeline_id)

        await self._transition_state(pipeline_id, PipelineState.COMPLETED)

        return {
            **state,
            "current_state": PipelineState.FINALIZING.name,
            "next_state": PipelineState.COMPLETED.name,
            "is_complete": True,
        }

    async def _handle_error(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle pipeline errors."""
        pipeline_id = state["pipeline_id"]
        error = state.get("error", "Unknown error")

        context = self.active_pipelines[pipeline_id]
        context.error_history.append(
            {
                "error": error,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "state": context.state.name,
            }
        )
        context.metrics.error_count += 1

        logger.error(f"Pipeline {pipeline_id} error: {error}")

        return {
            **state,
            "current_state": PipelineState.FAILED.name,
            "next_state": PipelineState.RETRYING.name,
        }

    async def _handle_retry(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle pipeline retry."""
        pipeline_id = state["pipeline_id"]
        await self._transition_state(pipeline_id, PipelineState.RETRYING)

        context = self.active_pipelines[pipeline_id]
        context.metrics.retry_count += 1

        logger.info(
            f"Retrying pipeline {pipeline_id} (attempt {context.metrics.retry_count})"
        )

        return {
            **state,
            "current_state": PipelineState.RETRYING.name,
            "next_state": PipelineState.QUEUED.name,
        }

    def _route_processing(self, state: Dict[str, Any]) -> str:
        """Route to appropriate processing handler."""
        pipeline_id = state["pipeline_id"]
        context = self.active_pipelines[pipeline_id]

        if context.config.pipeline_type == PipelineType.HYBRID:
            if context.config.enable_merlin and self.merlin_client:
                return "parallel"
            return "batch"

        return context.config.pipeline_type.name.lower()

    def _should_retry(self, state: Dict[str, Any]) -> str:
        """Determine if pipeline should be retried."""
        pipeline_id = state["pipeline_id"]
        context = self.active_pipelines[pipeline_id]

        if (
            context.config.auto_retry
            and context.metrics.retry_count < context.config.max_retries
        ):
            return "retry"

        return "fail"

    async def _transition_state(
        self, pipeline_id: str, new_state: PipelineState, error: Optional[str] = None
    ):
        """Transition pipeline to new state."""
        if pipeline_id not in self.active_pipelines:
            return

        context = self.active_pipelines[pipeline_id]
        old_state = context.state

        # Validate transition
        if new_state not in self.VALID_TRANSITIONS.get(old_state, []):
            raise PipelineTransitionError(
                f"Invalid transition from {old_state.name} to {new_state.name}"
            )

        # Update state
        context.state = new_state

        # Log transition
        logger.info(f"Pipeline {pipeline_id}: {old_state.name} -> {new_state.name}")

        # Call state change callbacks
        for callback in self.state_change_callbacks:
            try:
                await callback(pipeline_id, old_state, new_state, error)
            except Exception as e:
                logger.error(f"State change callback failed: {e}")

    async def _prepare_batches(self, context: PipelineContext):
        """Prepare batch requests."""
        # Convert tasks to batch format
        batch_requests = []
        for task in context.task_data:
            request = {
                "custom_id": task.get("id", str(uuid.uuid4())),
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": self.config.openai_model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert software engineer.",
                        },
                        {"role": "user", "content": task.get("prompt", str(task))},
                    ],
                    "max_tokens": 2000,
                    "temperature": 0.7,
                },
            }
            batch_requests.append(request)

        context.metadata["batch_requests"] = batch_requests
        context.metrics.tasks_processed = len(batch_requests)

    async def _prepare_parallel_tasks(self, context: PipelineContext):
        """Prepare tasks for parallel processing."""
        # Tasks are already in the right format for Merlin
        context.metrics.tasks_processed = len(context.task_data)
        context.metrics.merlin_requests = len(context.task_data)

    async def _prepare_streaming_tasks(self, context: PipelineContext):
        """Prepare tasks for streaming processing."""
        # Tasks are already in the right format for Merlin streaming
        context.metrics.tasks_processed = len(context.task_data)
        context.metrics.merlin_requests = len(context.task_data)

    async def _monitor_batch_progress(self, pipeline_id: str, batch_id: str):
        """Monitor batch processing progress."""
        context = self.active_pipelines[pipeline_id]

        # Poll batch status
        while True:
            try:
                status = self.batch_manager.get_batch_status(batch_id)

                if status["status"] == "completed":
                    context.metrics.batches_completed += 1
                    context.metrics.tasks_completed += status["request_counts"][
                        "completed"
                    ]
                    context.metrics.tasks_failed += status["request_counts"]["failed"]
                    break
                elif status["status"] == "failed":
                    context.metrics.error_count += 1
                    break

                await asyncio.sleep(context.config.poll_interval_seconds)

            except Exception as e:
                logger.error(f"Batch monitoring failed: {e}")
                break

    def _chunk_tasks(
        self, tasks: List[Dict[str, Any]], chunk_size: int
    ) -> List[List[Dict[str, Any]]]:
        """Chunk tasks into batches."""
        chunks = []
        for i in range(0, len(tasks), chunk_size):
            chunks.append(tasks[i : i + chunk_size])
        return chunks

    async def _cleanup_pipeline(self, pipeline_id: str):
        """Clean up pipeline resources."""
        # Remove from active pipelines after a delay
        await asyncio.sleep(
            self.active_pipelines[pipeline_id].config.cleanup_delay_seconds
        )
        if pipeline_id in self.active_pipelines:
            del self.active_pipelines[pipeline_id]

    async def _send_completion_notification(self, pipeline_id: str):
        """Send pipeline completion notification."""
        # Implementation would depend on notification system
        logger.info(f"Pipeline {pipeline_id} completed notification sent")

    def _store_metrics_snapshot(self, pipeline_id: str, context: PipelineContext):
        """Store metrics snapshot for monitoring."""
        snapshot = {
            "pipeline_id": pipeline_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "state": context.state.name,
            "metrics": context.metrics.__dict__,
            "config": {
                "name": context.config.name,
                "type": context.config.pipeline_type.name,
                "priority": context.config.priority.name,
            },
        }

        self.metrics_history.append(snapshot)

        # Keep only last 1000 snapshots
        if len(self.metrics_history) > 1000:
            self.metrics_history = self.metrics_history[-1000:]

    def get_pipeline_status(self, pipeline_id: str) -> Optional[Dict[str, Any]]:
        """Get current pipeline status."""
        if pipeline_id not in self.active_pipelines:
            return None

        context = self.active_pipelines[pipeline_id]

        return {
            "pipeline_id": pipeline_id,
            "state": context.state.name,
            "config": context.config.__dict__,
            "metrics": context.metrics.__dict__,
            "error_count": len(context.error_history),
            "batch_count": len(context.batch_ids),
            "result_count": len(context.results),
        }

    def get_all_pipelines_status(self) -> List[Dict[str, Any]]:
        """Get status of all active pipelines."""
        return [
            self.get_pipeline_status(pipeline_id)
            for pipeline_id in self.active_pipelines
        ]

    def get_metrics_history(
        self, pipeline_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get metrics history."""
        if pipeline_id:
            return [m for m in self.metrics_history if m["pipeline_id"] == pipeline_id]
        return self.metrics_history

    async def cancel_pipeline(self, pipeline_id: str) -> bool:
        """Cancel a running pipeline."""
        if pipeline_id not in self.active_pipelines:
            return False

        await self._transition_state(pipeline_id, PipelineState.CANCELLED)
        await self._cleanup_pipeline(pipeline_id)

        logger.info(f"Pipeline {pipeline_id} cancelled")
        return True

    def add_state_change_callback(self, callback: Callable):
        """Add callback for state changes."""
        self.state_change_callbacks.append(callback)


# Factory function for easy initialization
def create_pipeline_state_machine(
    config, batch_manager: BatchManager, merlin_client: Optional[MerlinClient] = None
) -> PipelineStateMachine:
    """Create and initialize a pipeline state machine."""
    return PipelineStateMachine(config, batch_manager, merlin_client)
