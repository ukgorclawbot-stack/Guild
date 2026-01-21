"""
Performance Tracking Utilities for Plugin Orchestration

This module provides comprehensive performance tracking and metrics collection
for the plugin discovery and orchestration pipeline.
"""

from typing import Dict, List, Any, Optional
import time
import statistics
from dataclasses import dataclass, field
from collections import defaultdict, deque
from loguru import logger


@dataclass
class PerformanceMetric:
    """Individual performance metric"""
    name: str
    value: float
    timestamp: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SessionMetrics:
    """Metrics for a discovery/synthesis session"""
    session_id: str
    session_type: str  # "discovery", "synthesis", "orchestration"
    start_time: float
    end_time: Optional[float] = None
    success: bool = False
    metrics: List[PerformanceMetric] = field(default_factory=list)
    error_message: Optional[str] = None
    
    @property
    def duration(self) -> float:
        """Get session duration"""
        if self.end_time:
            return self.end_time - self.start_time
        return time.time() - self.start_time


class DiscoveryPerformanceTracker:
    """Revolutionary performance tracking for plugin discovery pipeline"""
    
    def __init__(self, max_history_size: int = 10000):
        self.max_history_size = max_history_size
        
        # Session tracking
        self.active_sessions: Dict[str, SessionMetrics] = {}
        self.completed_sessions: deque = deque(maxlen=max_history_size)
        
        # Aggregated metrics
        self.total_sessions = 0
        self.successful_sessions = 0
        self.failed_sessions = 0
        
        # Performance metrics by type
        self.discovery_metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self.synthesis_metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self.orchestration_metrics: Dict[str, deque] = defaultdict(lambda: deque(1000))
        
        # Error tracking
        self.error_counts: Dict[str, int] = defaultdict(int)
        self.error_patterns: Dict[str, List[str]] = defaultdict(list)
        
        logger.info("📊 Discovery Performance Tracker initialized")
    
    async def initialize(self):
        """Initialize performance tracker"""
        logger.info("🚀 Performance tracker initialization complete")
    
    def start_session(self, session_id: str, session_type: str) -> SessionMetrics:
        """Start tracking a new session"""
        
        session = SessionMetrics(
            session_id=session_id,
            session_type=session_type,
            start_time=time.time()
        )
        
        self.active_sessions[session_id] = session
        logger.debug(f"📈 Started tracking session: {session_id} ({session_type})")
        
        return session
    
    def end_session(self, session_id: str, success: bool = True, error_message: Optional[str] = None):
        """End session tracking"""
        
        if session_id not in self.active_sessions:
            logger.warning(f"⚠️ Attempted to end unknown session: {session_id}")
            return
        
        session = self.active_sessions[session_id]
        session.end_time = time.time()
        session.success = success
        session.error_message = error_message
        
        # Move to completed sessions
        self.completed_sessions.append(session)
        del self.active_sessions[session_id]
        
        # Update aggregated metrics
        self.total_sessions += 1
        if success:
            self.successful_sessions += 1
        else:
            self.failed_sessions += 1
            if error_message:
                self.error_counts[error_message] += 1
        
        logger.debug(f"📊 Ended session: {session_id} (success: {success}, duration: {session.duration:.2f}s)")
    
    def record_metric(self, session_id: str, metric_name: str, value: float, metadata: Dict[str, Any] = None):
        """Record a performance metric for a session"""
        
        if session_id not in self.active_sessions:
            logger.warning(f"⚠️ Attempted to record metric for unknown session: {session_id}")
            return
        
        if metadata is None:
            metadata = {}
        
        metric = PerformanceMetric(
            name=metric_name,
            value=value,
            timestamp=time.time(),
            metadata=metadata
        )
        
        session = self.active_sessions[session_id]
        session.metrics.append(metric)
        
        # Also store in type-specific metrics
        if session.session_type == "discovery":
            self.discovery_metrics[metric_name].append(value)
        elif session.session_type == "synthesis":
            self.synthesis_metrics[metric_name].append(value)
        elif session.session_type == "orchestration":
            self.orchestration_metrics[metric_name].append(value)
        
        logger.debug(f"📊 Recorded metric {metric_name}={value} for session {session_id}")
    
    async def record_discovery_session(self,
                                     search_criteria: Any,
                                     repositories_found: int,
                                     candidates_analyzed: int,
                                     final_candidates: int,
                                     pipeline_time: float,
                                     success_rate: float,
                                     enhancement_effectiveness: float):
        """Record a complete discovery session"""
        
        session_id = f"discovery_{int(time.time())}"
        session = self.start_session(session_id, "discovery")
        
        # Record individual metrics
        self.record_metric(session_id, "repositories_found", repositories_found)
        self.record_metric(session_id, "candidates_analyzed", candidates_analyzed)
        self.record_metric(session_id, "final_candidates", final_candidates)
        self.record_metric(session_id, "pipeline_time", pipeline_time)
        self.record_metric(session_id, "success_rate", success_rate)
        self.record_metric(session_id, "enhancement_effectiveness", enhancement_effectiveness)
        
        # Calculate derived metrics
        analysis_efficiency = candidates_analyzed / repositories_found if repositories_found > 0 else 0
        selection_efficiency = final_candidates / candidates_analyzed if candidates_analyzed > 0 else 0
        
        self.record_metric(session_id, "analysis_efficiency", analysis_efficiency)
        self.record_metric(session_id, "selection_efficiency", selection_efficiency)
        
        # End session
        self.end_session(session_id, success=success_rate > 0.5)
        
        logger.info(f"📊 Recorded discovery session: {repositories_found} repos → {final_candidates} candidates "
                   f"in {pipeline_time:.2f}s (success rate: {success_rate:.2f})")
    
    async def record_failure(self, context: Any, error_message: str):
        """Record a failure for analysis"""
        
        session_id = f"failure_{int(time.time())}"
        session = self.start_session(session_id, "failure")
        
        self.end_session(session_id, success=False, error_message=error_message)
        
        # Track error patterns
        error_type = error_message.split(':')[0] if ':' in error_message else error_message
        self.error_patterns[error_type].append(error_message)
        
        logger.warning(f"❌ Recorded failure: {error_message}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive performance statistics"""
        
        # Calculate success rate
        success_rate = self.successful_sessions / self.total_sessions if self.total_sessions > 0 else 0
        
        # Calculate average metrics
        avg_metrics = {}
        for metric_name, values in self.discovery_metrics.items():
            if values:
                avg_metrics[f"avg_{metric_name}"] = statistics.mean(values)
                avg_metrics[f"median_{metric_name}"] = statistics.median(values)
                if len(values) > 1:
                    avg_metrics[f"stdev_{metric_name}"] = statistics.stdev(values)
        
        # Recent performance (last 100 sessions)
        recent_sessions = list(self.completed_sessions)[-100:]
        recent_success_rate = (
            sum(1 for s in recent_sessions if s.success) / len(recent_sessions)
            if recent_sessions else 0
        )
        
        recent_avg_duration = (
            statistics.mean([s.duration for s in recent_sessions])
            if recent_sessions else 0
        )
        
        return {
            "overall_statistics": {
                "total_sessions": self.total_sessions,
                "successful_sessions": self.successful_sessions,
                "failed_sessions": self.failed_sessions,
                "success_rate": success_rate,
                "active_sessions": len(self.active_sessions)
            },
            "performance_metrics": avg_metrics,
            "recent_performance": {
                "recent_sessions_count": len(recent_sessions),
                "recent_success_rate": recent_success_rate,
                "recent_avg_duration": recent_avg_duration
            },
            "error_analysis": {
                "error_counts": dict(self.error_counts),
                "top_errors": sorted(self.error_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            }
        }
    
    def get_cache_hit_rate(self) -> float:
        """Get cache hit rate from discovery metrics"""
        
        cache_hits = list(self.discovery_metrics.get("cache_hits", []))
        total_requests = list(self.discovery_metrics.get("total_requests", []))
        
        if cache_hits and total_requests and len(cache_hits) == len(total_requests):
            recent_hits = sum(cache_hits[-10:])  # Last 10 sessions
            recent_total = sum(total_requests[-10:])
            return recent_hits / recent_total if recent_total > 0 else 0
        
        return 0.0
    
    def get_trend_analysis(self, metric_name: str, window_size: int = 50) -> Dict[str, Any]:
        """Analyze trends for a specific metric"""
        
        values = []
        for metric_dict in [self.discovery_metrics, self.synthesis_metrics, self.orchestration_metrics]:
            if metric_name in metric_dict:
                values.extend(list(metric_dict[metric_name]))
        
        if len(values) < window_size:
            return {"trend": "insufficient_data", "values_count": len(values)}
        
        # Take recent values
        recent_values = values[-window_size:]
        
        # Calculate trend
        x = list(range(len(recent_values)))
        y = recent_values
        
        # Simple linear regression for trend
        n = len(x)
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_x2 = sum(x[i] ** 2 for i in range(n))
        
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2)
        
        trend_direction = "improving" if slope > 0.01 else "declining" if slope < -0.01 else "stable"
        
        return {
            "trend": trend_direction,
            "slope": slope,
            "recent_average": statistics.mean(recent_values),
            "recent_median": statistics.median(recent_values),
            "values_count": len(values),
            "window_size": window_size
        }
    
    def export_metrics(self, format: str = "dict") -> Any:
        """Export metrics in specified format"""
        
        if format == "dict":
            return {
                "sessions": [
                    {
                        "session_id": session.session_id,
                        "session_type": session.session_type,
                        "start_time": session.start_time,
                        "end_time": session.end_time,
                        "duration": session.duration,
                        "success": session.success,
                        "metrics": [
                            {
                                "name": metric.name,
                                "value": metric.value,
                                "timestamp": metric.timestamp,
                                "metadata": metric.metadata
                            }
                            for metric in session.metrics
                        ]
                    }
                    for session in self.completed_sessions
                ],
                "aggregated_metrics": self.get_stats()
            }
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def reset_metrics(self):
        """Reset all metrics (use with caution)"""
        
        logger.warning("🔄 Resetting all performance metrics")
        
        self.active_sessions.clear()
        self.completed_sessions.clear()
        self.total_sessions = 0
        self.successful_sessions = 0
        self.failed_sessions = 0
        self.discovery_metrics.clear()
        self.synthesis_metrics.clear()
        self.orchestration_metrics.clear()
        self.error_counts.clear()
        self.error_patterns.clear()
        
        logger.info("✅ Performance metrics reset complete")