"""System monitoring and performance tracking utilities."""

import psutil
import time
import threading
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

from ..config import get_config


@dataclass
class SystemMetrics:
    """System resource metrics."""
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    disk_usage_percent: float
    active_threads: int


@dataclass
class PerformanceMetrics:
    """Performance metrics for meta-learning operations."""
    operation_name: str
    start_time: datetime
    end_time: Optional[datetime]
    duration: Optional[timedelta]
    success: bool
    metrics: Dict[str, Any]
    error_message: Optional[str] = None


class SystemMonitor:
    """Monitors system resources and enforces limits."""
    
    def __init__(self):
        self.config = get_config()
        self.logger = logging.getLogger("meta_learning.monitor")
        self._monitoring = False
        self._monitor_thread = None
        self._metrics_history = []
        self._alert_callbacks = []
    
    def start_monitoring(self, interval: float = 1.0) -> None:
        """Start system monitoring."""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            args=(interval,),
            daemon=True
        )
        self._monitor_thread.start()
        self.logger.info("System monitoring started")
    
    def stop_monitoring(self) -> None:
        """Stop system monitoring."""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5.0)
        self.logger.info("System monitoring stopped")
    
    def _monitor_loop(self, interval: float) -> None:
        """Main monitoring loop."""
        while self._monitoring:
            try:
                metrics = self._collect_metrics()
                self._metrics_history.append(metrics)
                
                # Keep only recent metrics (last hour)
                cutoff_time = datetime.now() - timedelta(hours=1)
                self._metrics_history = [
                    m for m in self._metrics_history 
                    if m.timestamp > cutoff_time
                ]
                
                # Check for resource limit violations
                self._check_resource_limits(metrics)
                
                time.sleep(interval)
                
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}")
                time.sleep(interval)
    
    def _collect_metrics(self) -> SystemMetrics:
        """Collect current system metrics."""
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        return SystemMetrics(
            timestamp=datetime.now(),
            cpu_percent=psutil.cpu_percent(interval=0.1),
            memory_percent=memory.percent,
            memory_used_mb=memory.used / (1024 * 1024),
            disk_usage_percent=disk.percent,
            active_threads=threading.active_count()
        )
    
    def _check_resource_limits(self, metrics: SystemMetrics) -> None:
        """Check if resource limits are exceeded."""
        if metrics.cpu_percent > self.config.resource_limit_cpu_percent:
            self._trigger_alert(
                "CPU_LIMIT_EXCEEDED",
                f"CPU usage {metrics.cpu_percent:.1f}% exceeds limit {self.config.resource_limit_cpu_percent}%"
            )
        
        if metrics.memory_used_mb > self.config.resource_limit_memory_mb:
            self._trigger_alert(
                "MEMORY_LIMIT_EXCEEDED", 
                f"Memory usage {metrics.memory_used_mb:.1f}MB exceeds limit {self.config.resource_limit_memory_mb}MB"
            )
    
    def _trigger_alert(self, alert_type: str, message: str) -> None:
        """Trigger a resource limit alert."""
        self.logger.warning(f"ALERT [{alert_type}]: {message}")
        
        for callback in self._alert_callbacks:
            try:
                callback(alert_type, message)
            except Exception as e:
                self.logger.error(f"Error in alert callback: {e}")
    
    def add_alert_callback(self, callback: Callable[[str, str], None]) -> None:
        """Add a callback for resource alerts."""
        self._alert_callbacks.append(callback)
    
    def get_current_metrics(self) -> SystemMetrics:
        """Get current system metrics."""
        return self._collect_metrics()
    
    def get_metrics_history(self) -> List[SystemMetrics]:
        """Get recent metrics history."""
        return self._metrics_history.copy()


class PerformanceTracker:
    """Tracks performance of meta-learning operations."""
    
    def __init__(self):
        self.logger = logging.getLogger("meta_learning.performance")
        self._active_operations = {}
        self._completed_operations = []
    
    def start_operation(self, operation_name: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Start tracking an operation."""
        operation_id = f"{operation_name}_{int(time.time() * 1000)}"
        
        metrics = PerformanceMetrics(
            operation_name=operation_name,
            start_time=datetime.now(),
            end_time=None,
            duration=None,
            success=False,
            metrics=metadata or {}
        )
        
        self._active_operations[operation_id] = metrics
        self.logger.info(f"Started tracking operation: {operation_name} (ID: {operation_id})")
        
        return operation_id
    
    def end_operation(self, operation_id: str, success: bool = True, 
                     final_metrics: Optional[Dict[str, Any]] = None,
                     error_message: Optional[str] = None) -> None:
        """End tracking an operation."""
        if operation_id not in self._active_operations:
            self.logger.warning(f"Unknown operation ID: {operation_id}")
            return
        
        metrics = self._active_operations.pop(operation_id)
        metrics.end_time = datetime.now()
        metrics.duration = metrics.end_time - metrics.start_time
        metrics.success = success
        metrics.error_message = error_message
        
        if final_metrics:
            metrics.metrics.update(final_metrics)
        
        self._completed_operations.append(metrics)
        
        # Keep only recent operations (last 24 hours)
        cutoff_time = datetime.now() - timedelta(hours=24)
        self._completed_operations = [
            op for op in self._completed_operations
            if op.start_time > cutoff_time
        ]
        
        status = "SUCCESS" if success else "FAILED"
        self.logger.info(
            f"Operation {metrics.operation_name} {status} "
            f"(Duration: {metrics.duration}, ID: {operation_id})"
        )
    
    def get_operation_stats(self) -> Dict[str, Any]:
        """Get statistics about tracked operations."""
        total_ops = len(self._completed_operations)
        successful_ops = sum(1 for op in self._completed_operations if op.success)
        
        if total_ops == 0:
            return {
                "total_operations": 0,
                "success_rate": 0.0,
                "average_duration": None,
                "active_operations": len(self._active_operations)
            }
        
        avg_duration = sum(
            (op.duration.total_seconds() for op in self._completed_operations if op.duration),
            0.0
        ) / total_ops
        
        return {
            "total_operations": total_ops,
            "success_rate": successful_ops / total_ops,
            "average_duration_seconds": avg_duration,
            "active_operations": len(self._active_operations)
        }