"""
Phase 5.2: Streaming Support - Real-time task output and progressive result delivery

Enables:
- Real-time output streaming from tasks
- Progressive result delivery without waiting for completion
- Webhook notifications for task events
- Server-sent events (SSE) for browser clients
- Stream aggregation for multi-task workflows
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional, List, Dict, Any, AsyncIterator
import asyncio
import json
from datetime import datetime
from queue import Queue
from threading import Thread, Event
import time


class StreamEventType(Enum):
    """Types of streaming events."""
    TASK_STARTED = "task_started"
    TASK_OUTPUT = "task_output"
    TASK_PROGRESS = "task_progress"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    ERROR = "error"


@dataclass
class StreamEvent:
    """Individual streaming event."""
    event_type: StreamEventType
    task_id: str
    timestamp: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)
    workflow_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "event_type": self.event_type.value,
            "task_id": self.task_id,
            "workflow_id": self.workflow_id,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data
        }
    
    def to_json(self) -> str:
        """Convert to JSON."""
        return json.dumps(self.to_dict())
    
    def to_sse(self) -> str:
        """Convert to Server-Sent Event format."""
        return f"data: {self.to_json()}\n\n"


@dataclass
class StreamConfig:
    """Configuration for streaming."""
    buffer_size: int = 1000          # Event queue size
    flush_interval_ms: float = 100.0 # Flush frequency
    max_event_size_kb: int = 100     # Max event size
    enable_webhooks: bool = False    # Enable webhook notifications
    webhook_url: Optional[str] = None
    webhook_timeout_ms: float = 5000.0


class StreamBuffer:
    """Buffer for stream events with auto-flush."""
    
    def __init__(self, config: StreamConfig = StreamConfig()):
        self.config = config
        self.events: Queue = Queue(maxsize=config.buffer_size)
        self.listeners: List[Callable[[StreamEvent], None]] = []
        self.is_running = False
        self._flush_thread: Optional[Thread] = None
    
    def add_event(self, event: StreamEvent) -> bool:
        """Add event to buffer."""
        try:
            self.events.put(event, block=False)
            return True
        except:
            return False
    
    def subscribe(self, listener: Callable[[StreamEvent], None]) -> None:
        """Subscribe to stream events."""
        self.listeners.append(listener)
    
    def unsubscribe(self, listener: Callable[[StreamEvent], None]) -> None:
        """Unsubscribe from stream events."""
        if listener in self.listeners:
            self.listeners.remove(listener)
    
    def start(self) -> None:
        """Start background flushing."""
        if not self.is_running:
            self.is_running = True
            self._flush_thread = Thread(target=self._flush_loop, daemon=True)
            self._flush_thread.start()
    
    def stop(self) -> None:
        """Stop background flushing."""
        self.is_running = False
        if self._flush_thread:
            self._flush_thread.join(timeout=5)
    
    def _flush_loop(self) -> None:
        """Background flushing loop."""
        while self.is_running:
            try:
                event = self.events.get(timeout=self.config.flush_interval_ms / 1000.0)
                for listener in self.listeners:
                    try:
                        listener(event)
                    except Exception as e:
                        print(f"Listener error: {e}")
            except:
                pass
    
    def flush(self) -> List[StreamEvent]:
        """Flush all pending events."""
        events = []
        while not self.events.empty():
            try:
                events.append(self.events.get_nowait())
            except:
                break
        return events


class TaskStream:
    """Real-time stream for a single task."""
    
    def __init__(self, task_id: str, workflow_id: Optional[str] = None):
        self.task_id = task_id
        self.workflow_id = workflow_id
        self.buffer = StreamBuffer()
        self.listeners: List[Callable[[StreamEvent], None]] = []
        self.output_lines: List[str] = []
        self.progress: float = 0.0
        self.status = "pending"
    
    def emit_started(self) -> None:
        """Emit task started event."""
        event = StreamEvent(
            event_type=StreamEventType.TASK_STARTED,
            task_id=self.task_id,
            workflow_id=self.workflow_id,
            data={"status": "started"}
        )
        self._notify(event)
    
    def emit_output(self, output: str, append: bool = True) -> None:
        """Emit task output event."""
        if append:
            self.output_lines.append(output)
        
        event = StreamEvent(
            event_type=StreamEventType.TASK_OUTPUT,
            task_id=self.task_id,
            workflow_id=self.workflow_id,
            data={
                "output": output,
                "line_count": len(self.output_lines)
            }
        )
        self._notify(event)
    
    def emit_progress(self, percent: float, message: str = "") -> None:
        """Emit progress update."""
        self.progress = min(100.0, max(0.0, percent))
        
        event = StreamEvent(
            event_type=StreamEventType.TASK_PROGRESS,
            task_id=self.task_id,
            workflow_id=self.workflow_id,
            data={
                "progress": self.progress,
                "message": message
            }
        )
        self._notify(event)
    
    def emit_completed(self, result: Any) -> None:
        """Emit task completed event."""
        self.status = "completed"
        self.progress = 100.0
        
        event = StreamEvent(
            event_type=StreamEventType.TASK_COMPLETED,
            task_id=self.task_id,
            workflow_id=self.workflow_id,
            data={
                "result": str(result)[:500],  # Truncate large results
                "output_lines": len(self.output_lines),
                "final_progress": 100.0
            }
        )
        self._notify(event)
    
    def emit_failed(self, error: str) -> None:
        """Emit task failed event."""
        self.status = "failed"
        
        event = StreamEvent(
            event_type=StreamEventType.TASK_FAILED,
            task_id=self.task_id,
            workflow_id=self.workflow_id,
            data={
                "error": error,
                "output_lines": len(self.output_lines)
            }
        )
        self._notify(event)
    
    def subscribe(self, listener: Callable[[StreamEvent], None]) -> None:
        """Subscribe to stream events."""
        self.listeners.append(listener)
        self.buffer.subscribe(listener)
    
    def _notify(self, event: StreamEvent) -> None:
        """Notify all listeners."""
        for listener in self.listeners:
            try:
                listener(event)
            except Exception as e:
                print(f"Listener error: {e}")


class WorkflowStream:
    """Stream aggregator for entire workflows."""
    
    def __init__(self, workflow_id: str, config: StreamConfig = StreamConfig()):
        self.workflow_id = workflow_id
        self.config = config
        self.task_streams: Dict[str, TaskStream] = {}
        self.event_history: List[StreamEvent] = []
        self.listeners: List[Callable[[StreamEvent], None]] = []
        self.buffer = StreamBuffer(config)
        self.start_time = datetime.now()
    
    def get_task_stream(self, task_id: str) -> TaskStream:
        """Get or create stream for task."""
        if task_id not in self.task_streams:
            stream = TaskStream(task_id, self.workflow_id)
            stream.subscribe(self._on_event)
            self.task_streams[task_id] = stream
        return self.task_streams[task_id]
    
    def emit_started(self) -> None:
        """Emit workflow started event."""
        event = StreamEvent(
            event_type=StreamEventType.WORKFLOW_STARTED,
            task_id=self.workflow_id,
            workflow_id=self.workflow_id,
            data={"task_count": len(self.task_streams)}
        )
        self._notify(event)
    
    def emit_completed(self) -> None:
        """Emit workflow completed event."""
        elapsed_ms = (datetime.now() - self.start_time).total_seconds() * 1000
        
        event = StreamEvent(
            event_type=StreamEventType.WORKFLOW_COMPLETED,
            task_id=self.workflow_id,
            workflow_id=self.workflow_id,
            data={
                "task_count": len(self.task_streams),
                "elapsed_ms": elapsed_ms,
                "events": len(self.event_history)
            }
        )
        self._notify(event)
    
    def subscribe(self, listener: Callable[[StreamEvent], None]) -> None:
        """Subscribe to workflow events."""
        self.listeners.append(listener)
        self.buffer.subscribe(listener)
    
    def get_history(self, task_id: Optional[str] = None) -> List[StreamEvent]:
        """Get event history."""
        if task_id:
            return [e for e in self.event_history if e.task_id == task_id]
        return self.event_history
    
    def _on_event(self, event: StreamEvent) -> None:
        """Handle event from task stream."""
        self.event_history.append(event)
        self._notify(event)
    
    def _notify(self, event: StreamEvent) -> None:
        """Notify all listeners."""
        for listener in self.listeners:
            try:
                listener(event)
            except Exception as e:
                print(f"Listener error: {e}")


class WebhookNotifier:
    """Send events to webhook endpoints."""
    
    def __init__(self, webhook_url: str, timeout_ms: float = 5000.0):
        self.webhook_url = webhook_url
        self.timeout_ms = timeout_ms
        self.queue: Queue = Queue()
        self._thread = Thread(target=self._send_loop, daemon=True)
        self._running = False
    
    def start(self) -> None:
        """Start webhook sender."""
        if not self._running:
            self._running = True
            self._thread.start()
    
    def stop(self) -> None:
        """Stop webhook sender."""
        self._running = False
        self._thread.join(timeout=5)
    
    def send_event(self, event: StreamEvent) -> None:
        """Queue event for webhook delivery."""
        try:
            self.queue.put(event, block=False)
        except:
            pass
    
    def _send_loop(self) -> None:
        """Background webhook sending loop."""
        import requests
        
        while self._running:
            try:
                event = self.queue.get(timeout=1.0)
                try:
                    requests.post(
                        self.webhook_url,
                        json=event.to_dict(),
                        timeout=self.timeout_ms / 1000.0
                    )
                except Exception as e:
                    print(f"Webhook error: {e}")
            except:
                pass


class StreamingOrchestrator:
    """Orchestrator with streaming support."""
    
    def __init__(self, enable_streaming: bool = True, config: StreamConfig = StreamConfig()):
        self.enable_streaming = enable_streaming
        self.config = config
        self.workflow_streams: Dict[str, WorkflowStream] = {}
        self.webhooks: List[WebhookNotifier] = []
    
    def get_workflow_stream(self, workflow_id: str) -> WorkflowStream:
        """Get or create stream for workflow."""
        if workflow_id not in self.workflow_streams:
            stream = WorkflowStream(workflow_id, self.config)
            if self.config.enable_webhooks and self.config.webhook_url:
                notifier = WebhookNotifier(
                    self.config.webhook_url,
                    self.config.webhook_timeout_ms
                )
                notifier.start()
                stream.subscribe(notifier.send_event)
                self.webhooks.append(notifier)
            self.workflow_streams[workflow_id] = stream
        return self.workflow_streams[workflow_id]
    
    def get_task_stream(self, workflow_id: str, task_id: str) -> TaskStream:
        """Get stream for specific task."""
        workflow_stream = self.get_workflow_stream(workflow_id)
        return workflow_stream.get_task_stream(task_id)
    
    def close(self) -> None:
        """Clean up resources."""
        for notifier in self.webhooks:
            notifier.stop()


# Integration helper
def enable_workflow_streaming(workflow_engine, orchestrator: StreamingOrchestrator):
    """Enable streaming on workflow engine."""
    original_execute = workflow_engine.execute_sequential
    
    def execute_with_streaming(*args, **kwargs):
        workflow_id = kwargs.get('workflow_id', 'default')
        stream = orchestrator.get_workflow_stream(workflow_id)
        stream.emit_started()
        
        try:
            result = original_execute(*args, **kwargs)
            stream.emit_completed()
            return result
        except Exception as e:
            stream.emit_failed(str(e))
            raise
    
    workflow_engine.execute_sequential = execute_with_streaming
    return workflow_engine
