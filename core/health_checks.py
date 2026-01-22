"""
Health check endpoints for AAS Hub and infrastructure monitoring.
Provides standardized health/readiness/liveness endpoints for orchestration.
"""

from datetime import datetime
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import asyncio


class HealthStatus(Enum):
    """Health status enumeration."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class HealthMetrics:
    """Metrics for system health."""
    uptime_seconds: float = 0.0
    memory_mb: float = 0.0
    cpu_percent: float = 0.0
    active_plugins: int = 0
    active_connections: int = 0
    request_count: int = 0
    error_count: int = 0
    error_rate: float = 0.0
    last_error: Optional[str] = None
    last_error_time: Optional[datetime] = None


@dataclass
class HealthCheckResult:
    """Result of a health check."""
    status: HealthStatus = HealthStatus.UNKNOWN
    timestamp: datetime = field(default_factory=datetime.now)
    metrics: HealthMetrics = field(default_factory=HealthMetrics)
    components: Dict[str, bool] = field(default_factory=dict)
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)


class HealthChecker:
    """Performs health checks on system components."""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize health checker."""
        self.config = config or {}
        self.start_time = datetime.now()
        self.metrics = HealthMetrics()
        self.components_status: Dict[str, bool] = {}
        self.request_count = 0
        self.error_count = 0
        self.last_error: Optional[str] = None
        self.last_error_time: Optional[datetime] = None
    
    def record_request(self, success: bool = True, error_msg: Optional[str] = None):
        """Record request for metrics."""
        self.request_count += 1
        if not success:
            self.error_count += 1
            self.last_error = error_msg
            self.last_error_time = datetime.now()
    
    async def check_component(self, component_name: str, check_fn) -> bool:
        """Check a single component."""
        try:
            if asyncio.iscoroutinefunction(check_fn):
                result = await check_fn()
            else:
                result = check_fn()
            self.components_status[component_name] = bool(result)
            return bool(result)
        except Exception as e:
            self.components_status[component_name] = False
            self.record_request(False, str(e))
            return False
    
    def _calculate_metrics(self) -> HealthMetrics:
        """Calculate current metrics."""
        import psutil
        
        process = psutil.Process()
        uptime = (datetime.now() - self.start_time).total_seconds()
        memory_mb = process.memory_info().rss / 1024 / 1024
        cpu_percent = process.cpu_percent(interval=0.1)
        error_rate = (
            self.error_count / self.request_count
            if self.request_count > 0 else 0.0
        )
        
        return HealthMetrics(
            uptime_seconds=uptime,
            memory_mb=memory_mb,
            cpu_percent=cpu_percent,
            active_plugins=len([v for v in self.components_status.values() if v]),
            active_connections=self.request_count,
            request_count=self.request_count,
            error_count=self.error_count,
            error_rate=error_rate,
            last_error=self.last_error,
            last_error_time=self.last_error_time
        )
    
    def _determine_status(self) -> HealthStatus:
        """Determine overall health status."""
        if not self.components_status:
            return HealthStatus.UNKNOWN
        
        healthy_count = sum(1 for v in self.components_status.values() if v)
        total_count = len(self.components_status)
        
        if healthy_count == total_count:
            return HealthStatus.HEALTHY
        elif healthy_count > total_count / 2:
            return HealthStatus.DEGRADED
        else:
            return HealthStatus.UNHEALTHY
    
    async def get_health(self) -> HealthCheckResult:
        """Get overall health status."""
        metrics = self._calculate_metrics()
        status = self._determine_status()
        
        return HealthCheckResult(
            status=status,
            timestamp=datetime.now(),
            metrics=metrics,
            components=self.components_status,
            message=f"System is {status.value}",
            details={
                "uptime_hours": round(metrics.uptime_seconds / 3600, 2),
                "memory_mb": round(metrics.memory_mb, 1),
                "cpu_percent": round(metrics.cpu_percent, 1),
                "error_rate": round(metrics.error_rate * 100, 2),
                "healthy_components": sum(1 for v in self.components_status.values() if v),
                "total_components": len(self.components_status)
            }
        )
    
    async def get_ready(self) -> HealthCheckResult:
        """Get readiness status."""
        # Check if all critical components are ready
        ready = all(self.components_status.values()) if self.components_status else False
        
        status = HealthStatus.HEALTHY if ready else HealthStatus.UNHEALTHY
        
        return HealthCheckResult(
            status=status,
            timestamp=datetime.now(),
            message="Ready to serve requests" if ready else "Not ready",
            components=self.components_status
        )
    
    async def get_live(self) -> HealthCheckResult:
        """Get liveness status (is the process alive and responding)."""
        return HealthCheckResult(
            status=HealthStatus.HEALTHY,
            timestamp=datetime.now(),
            message="Process is alive",
            details={"uptime": round((datetime.now() - self.start_time).total_seconds())}
        )


class HealthEndpoints:
    """FastAPI endpoints for health checks."""
    
    def __init__(self, checker: Optional[HealthChecker] = None):
        """Initialize health endpoints."""
        self.checker = checker or HealthChecker()
    
    async def health(self) -> Dict[str, Any]:
        """GET /health - Overall system health."""
        result = await self.checker.get_health()
        return {
            "status": result.status.value,
            "timestamp": result.timestamp.isoformat(),
            "uptime_hours": result.details.get("uptime_hours", 0),
            "memory_mb": result.details.get("memory_mb", 0),
            "cpu_percent": result.details.get("cpu_percent", 0),
            "error_rate": f"{result.details.get('error_rate', 0)}%",
            "healthy_components": result.details.get("healthy_components", 0),
            "total_components": result.details.get("total_components", 0)
        }
    
    async def readiness(self) -> Dict[str, Any]:
        """GET /readiness - Readiness to serve traffic."""
        result = await self.checker.get_ready()
        return {
            "status": result.status.value,
            "ready": result.status == HealthStatus.HEALTHY,
            "message": result.message,
            "components": result.components
        }
    
    async def liveness(self) -> Dict[str, Any]:
        """GET /liveness - Liveness probe (is the process alive)."""
        result = await self.checker.get_live()
        return {
            "status": result.status.value,
            "alive": True,
            "uptime": result.details.get("uptime", 0)
        }


def setup_health_endpoints(app, checker: Optional[HealthChecker] = None):
    """Setup FastAPI health check endpoints."""
    endpoints = HealthEndpoints(checker)
    
    @app.get("/health")
    async def health():
        return await endpoints.health()
    
    @app.get("/readiness")
    async def readiness():
        return await endpoints.readiness()
    
    @app.get("/liveness")
    async def liveness():
        return await endpoints.liveness()
    
    return endpoints
