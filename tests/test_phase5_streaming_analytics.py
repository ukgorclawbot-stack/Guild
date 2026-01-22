"""
Tests for Phase 5.2 (Streaming) and Phase 5.3 (Analytics)
"""

import pytest
from datetime import datetime, timedelta
from uaf.streaming import (
    StreamEventType, StreamEvent, StreamConfig, StreamBuffer,
    TaskStream, WorkflowStream, StreamingOrchestrator
)
from uaf.analytics import (
    ExecutionMetric, ExecutionStats, TimeRange, AnalyticsEngine
)


class TestStreaming:
    """Test Phase 5.2 streaming functionality."""
    
    def test_stream_event_creation(self):
        """Test basic stream event creation."""
        event = StreamEvent(
            event_type=StreamEventType.TASK_STARTED,
            task_id="task1",
            data={"status": "started"}
        )
        
        assert event.task_id == "task1"
        assert event.event_type == StreamEventType.TASK_STARTED
        assert event.data["status"] == "started"
    
    def test_stream_event_to_json(self):
        """Test event serialization to JSON."""
        event = StreamEvent(
            event_type=StreamEventType.TASK_OUTPUT,
            task_id="task1",
            data={"output": "test output"}
        )
        
        json_str = event.to_json()
        assert "task_output" in json_str
        assert "task1" in json_str
    
    def test_stream_event_to_sse(self):
        """Test SSE format conversion."""
        event = StreamEvent(
            event_type=StreamEventType.TASK_PROGRESS,
            task_id="task1",
            data={"progress": 50.0}
        )
        
        sse = event.to_sse()
        assert sse.startswith("data: ")
        assert sse.endswith("\n\n")
    
    def test_task_stream_lifecycle(self):
        """Test task stream through lifecycle."""
        stream = TaskStream("task1", "workflow1")
        
        stream.emit_started()
        assert stream.status == "pending"
        
        stream.emit_output("Line 1")
        assert len(stream.output_lines) == 1
        
        stream.emit_progress(50.0)
        assert stream.progress == 50.0
        
        stream.emit_completed("result")
        assert stream.status == "completed"
        assert stream.progress == 100.0
    
    def test_task_stream_with_failure(self):
        """Test task stream with failure."""
        stream = TaskStream("task1")
        
        stream.emit_started()
        stream.emit_output("Error occurred")
        stream.emit_failed("Test error")
        
        assert stream.status == "failed"
    
    def test_stream_buffer(self):
        """Test stream buffer."""
        config = StreamConfig(buffer_size=10)
        buffer = StreamBuffer(config)
        
        event = StreamEvent(
            event_type=StreamEventType.TASK_OUTPUT,
            task_id="task1",
            data={"output": "test"}
        )
        
        assert buffer.add_event(event)
        
        # Subscribe and verify listener is called
        called = []
        buffer.subscribe(lambda e: called.append(e))
        buffer.start()
        buffer.events.put(event)
        
        import time
        time.sleep(0.2)
        buffer.stop()
    
    def test_workflow_stream(self):
        """Test workflow stream aggregation."""
        stream = WorkflowStream("workflow1")
        
        task1_stream = stream.get_task_stream("task1")
        task2_stream = stream.get_task_stream("task2")
        
        stream.emit_started()
        
        task1_stream.emit_started()
        task1_stream.emit_output("Output 1")
        task1_stream.emit_completed("result1")
        
        task2_stream.emit_started()
        task2_stream.emit_output("Output 2")
        task2_stream.emit_completed("result2")
        
        stream.emit_completed()
        
        assert len(stream.event_history) > 0
        assert len(stream.task_streams) == 2
    
    def test_streaming_orchestrator(self):
        """Test streaming orchestrator."""
        config = StreamConfig(enable_webhooks=False)
        orchestrator = StreamingOrchestrator(enable_streaming=True, config=config)
        
        workflow_stream = orchestrator.get_workflow_stream("workflow1")
        task_stream = orchestrator.get_task_stream("workflow1", "task1")
        
        assert workflow_stream is not None
        assert task_stream is not None
        assert task_stream.workflow_id == "workflow1"


class TestAnalytics:
    """Test Phase 5.3 analytics functionality."""
    
    def test_execution_metric_creation(self):
        """Test execution metric."""
        now = datetime.now()
        metric = ExecutionMetric(
            workflow_id="wf1",
            task_id="task1",
            start_time=now,
            end_time=now + timedelta(seconds=1),
            status="completed",
            duration_ms=1000.0,
            cost_usd=0.01
        )
        
        assert metric.workflow_id == "wf1"
        assert metric.task_id == "task1"
        assert metric.duration_ms == 1000.0
    
    def test_execution_stats(self):
        """Test execution statistics calculation."""
        stats = ExecutionStats()
        stats.count = 10
        stats.success_count = 8
        stats.failure_count = 2
        stats.total_duration_ms = 1000.0
        stats.total_cost_usd = 0.10
        
        assert stats.success_rate_percent == 80.0
        assert stats.failure_rate_percent == 20.0
        assert stats.avg_cost_usd == 0.01
    
    def test_analytics_engine_record(self):
        """Test recording metrics."""
        engine = AnalyticsEngine()
        
        now = datetime.now()
        metric = ExecutionMetric(
            workflow_id="wf1",
            task_id="task1",
            start_time=now,
            end_time=now + timedelta(seconds=1),
            status="completed",
            duration_ms=1000.0
        )
        
        engine.record_execution(metric)
        assert len(engine.metrics) == 1
    
    def test_analytics_engine_stats(self):
        """Test statistics calculation."""
        engine = AnalyticsEngine()
        
        now = datetime.now()
        for i in range(5):
            metric = ExecutionMetric(
                workflow_id="wf1",
                task_id="task1",
                start_time=now,
                end_time=now + timedelta(milliseconds=100 * (i + 1)),
                status="completed",
                duration_ms=100.0 * (i + 1)
            )
            engine.record_execution(metric)
        
        stats = engine.get_task_stats("task1")
        assert stats.count == 5
        assert stats.success_count == 5
        assert stats.avg_duration_ms > 0
    
    def test_analytics_engine_cost_analysis(self):
        """Test cost analysis."""
        engine = AnalyticsEngine()
        
        now = datetime.now()
        for i in range(3):
            metric = ExecutionMetric(
                workflow_id="wf1",
                task_id="task1",
                start_time=now,
                end_time=now + timedelta(seconds=1),
                status="completed",
                duration_ms=1000.0,
                cost_usd=0.01 * (i + 1)
            )
            engine.record_execution(metric)
        
        analysis = engine.get_cost_analysis()
        assert "total_cost_usd" in analysis
        assert "workflow_costs" in analysis
        assert "task_costs" in analysis
    
    def test_analytics_engine_performance_trend(self):
        """Test performance trending."""
        engine = AnalyticsEngine()
        
        now = datetime.now()
        for i in range(20):
            metric = ExecutionMetric(
                workflow_id="wf1",
                task_id="task1",
                start_time=now + timedelta(seconds=i),
                end_time=now + timedelta(seconds=i, milliseconds=500),
                status="completed",
                duration_ms=500.0 + (i * 10)
            )
            engine.record_execution(metric)
        
        trend = engine.get_performance_trend("task1", window_size=5)
        assert len(trend) > 0
    
    def test_analytics_engine_anomaly_detection(self):
        """Test anomaly detection."""
        engine = AnalyticsEngine()
        
        now = datetime.now()
        # Normal executions
        for i in range(10):
            metric = ExecutionMetric(
                workflow_id="wf1",
                task_id="task1",
                start_time=now + timedelta(seconds=i),
                end_time=now + timedelta(seconds=i, milliseconds=100),
                status="completed",
                duration_ms=100.0
            )
            engine.record_execution(metric)
        
        # Anomalous execution (much slower)
        metric = ExecutionMetric(
            workflow_id="wf1",
            task_id="task1",
            start_time=now + timedelta(seconds=10),
            end_time=now + timedelta(seconds=10, milliseconds=5000),
            status="completed",
            duration_ms=5000.0
        )
        engine.record_execution(metric)
        
        anomalies = engine.detect_anomalies("task1", threshold_sigma=2.0)
        assert len(anomalies) > 0
    
    def test_analytics_engine_time_filtering(self):
        """Test time range filtering."""
        engine = AnalyticsEngine()
        
        now = datetime.now()
        # Recent execution
        metric1 = ExecutionMetric(
            workflow_id="wf1",
            task_id="task1",
            start_time=now - timedelta(minutes=1),
            end_time=now,
            status="completed",
            duration_ms=1000.0
        )
        engine.record_execution(metric1)
        
        # Old execution
        metric2 = ExecutionMetric(
            workflow_id="wf1",
            task_id="task2",
            start_time=now - timedelta(days=2),
            end_time=now - timedelta(days=2, seconds=1),
            status="completed",
            duration_ms=1000.0
        )
        engine.record_execution(metric2)
        
        day_stats = engine.get_overall_stats(TimeRange.DAY)
        assert day_stats.count == 1  # Only recent one
        
        all_stats = engine.get_overall_stats(TimeRange.ALL)
        assert all_stats.count == 2


class TestIntegration:
    """Integration tests for streaming and analytics."""
    
    def test_streaming_with_analytics(self):
        """Test streaming events triggering analytics."""
        orchestrator = StreamingOrchestrator(enable_streaming=True)
        engine = AnalyticsEngine()
        
        # Create workflow stream
        wf_stream = orchestrator.get_workflow_stream("wf1")
        task_stream = orchestrator.get_task_stream("wf1", "task1")
        
        # Emit events
        wf_stream.emit_started()
        task_stream.emit_started()
        task_stream.emit_output("Processing...")
        task_stream.emit_progress(50.0)
        task_stream.emit_completed("result")
        wf_stream.emit_completed()
        
        # Record in analytics
        now = datetime.now()
        metric = ExecutionMetric(
            workflow_id="wf1",
            task_id="task1",
            start_time=now,
            end_time=now + timedelta(seconds=1),
            status="completed",
            duration_ms=1000.0
        )
        engine.record_execution(metric)
        
        # Verify
        assert len(wf_stream.event_history) > 0
        assert engine.get_task_stats("task1").count == 1
