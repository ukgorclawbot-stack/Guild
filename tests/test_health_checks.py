"""Tests for health check endpoints."""

import pytest
from datetime import datetime
from core.health_checks import (
    HealthStatus,
    HealthMetrics,
    HealthCheckResult,
    HealthChecker,
    HealthEndpoints
)


@pytest.fixture
def checker():
    """Create a health checker instance."""
    return HealthChecker()


@pytest.fixture
def endpoints():
    """Create health endpoints instance."""
    return HealthEndpoints()


def test_health_status_enum():
    """Test HealthStatus enum values."""
    assert HealthStatus.HEALTHY.value == "healthy"
    assert HealthStatus.DEGRADED.value == "degraded"
    assert HealthStatus.UNHEALTHY.value == "unhealthy"
    assert HealthStatus.UNKNOWN.value == "unknown"


def test_health_metrics_defaults():
    """Test HealthMetrics default values."""
    metrics = HealthMetrics()
    
    assert metrics.uptime_seconds == 0.0
    assert metrics.memory_mb == 0.0
    assert metrics.cpu_percent == 0.0
    assert metrics.active_plugins == 0
    assert metrics.active_connections == 0
    assert metrics.request_count == 0
    assert metrics.error_count == 0
    assert metrics.error_rate == 0.0
    assert metrics.last_error is None
    assert metrics.last_error_time is None


def test_health_check_result_defaults():
    """Test HealthCheckResult default values."""
    result = HealthCheckResult()
    
    assert result.status == HealthStatus.UNKNOWN
    assert isinstance(result.timestamp, datetime)
    assert isinstance(result.metrics, HealthMetrics)
    assert result.components == {}
    assert result.message == ""
    assert result.details == {}


def test_health_checker_initialization(checker):
    """Test HealthChecker initialization."""
    assert checker.start_time is not None
    assert checker.metrics is not None
    assert checker.components_status == {}
    assert checker.request_count == 0
    assert checker.error_count == 0
    assert checker.last_error is None


def test_health_checker_record_request(checker):
    """Test request recording."""
    checker.record_request(success=True)
    assert checker.request_count == 1
    assert checker.error_count == 0
    
    checker.record_request(success=False, error_msg="Test error")
    assert checker.request_count == 2
    assert checker.error_count == 1
    assert checker.last_error == "Test error"
    assert checker.last_error_time is not None


@pytest.mark.asyncio
async def test_health_checker_check_component_sync(checker):
    """Test checking a synchronous component."""
    def mock_check():
        return True
    
    result = await checker.check_component("test_component", mock_check)
    
    assert result is True
    assert checker.components_status["test_component"] is True


@pytest.mark.asyncio
async def test_health_checker_check_component_async(checker):
    """Test checking an asynchronous component."""
    async def mock_check():
        return True
    
    result = await checker.check_component("async_component", mock_check)
    
    assert result is True
    assert checker.components_status["async_component"] is True


@pytest.mark.asyncio
async def test_health_checker_check_component_failure(checker):
    """Test component check failure."""
    def mock_check():
        raise Exception("Component failed")
    
    result = await checker.check_component("failing_component", mock_check)
    
    assert result is False
    assert checker.components_status["failing_component"] is False


def test_health_checker_determine_status_unknown(checker):
    """Test status determination when no components checked."""
    status = checker._determine_status()
    assert status == HealthStatus.UNKNOWN


def test_health_checker_determine_status_healthy(checker):
    """Test status determination when all components healthy."""
    checker.components_status = {
        "component1": True,
        "component2": True,
        "component3": True
    }
    
    status = checker._determine_status()
    assert status == HealthStatus.HEALTHY


def test_health_checker_determine_status_degraded(checker):
    """Test status determination when some components unhealthy."""
    checker.components_status = {
        "component1": True,
        "component2": True,
        "component3": False
    }
    
    status = checker._determine_status()
    assert status == HealthStatus.DEGRADED


def test_health_checker_determine_status_unhealthy(checker):
    """Test status determination when most components unhealthy."""
    checker.components_status = {
        "component1": False,
        "component2": False,
        "component3": True
    }
    
    status = checker._determine_status()
    assert status == HealthStatus.UNHEALTHY


@pytest.mark.asyncio
async def test_health_checker_get_health(checker):
    """Test getting overall health."""
    checker.components_status = {"component1": True}
    checker.request_count = 100
    checker.error_count = 5
    
    result = await checker.get_health()
    
    assert result.status is not None
    assert isinstance(result.timestamp, datetime)
    assert result.metrics is not None
    assert "uptime_hours" in result.details
    assert "error_rate" in result.details


@pytest.mark.asyncio
async def test_health_checker_get_ready_all_ready(checker):
    """Test readiness when all components ready."""
    checker.components_status = {"component1": True, "component2": True}
    
    result = await checker.get_ready()
    
    assert result.status == HealthStatus.HEALTHY
    assert "Ready" in result.message


@pytest.mark.asyncio
async def test_health_checker_get_ready_not_ready(checker):
    """Test readiness when some components not ready."""
    checker.components_status = {"component1": True, "component2": False}
    
    result = await checker.get_ready()
    
    assert result.status == HealthStatus.UNHEALTHY
    assert "Not ready" in result.message


@pytest.mark.asyncio
async def test_health_checker_get_live(checker):
    """Test liveness check."""
    result = await checker.get_live()
    
    assert result.status == HealthStatus.HEALTHY
    assert "alive" in result.message.lower()


@pytest.mark.asyncio
async def test_health_endpoints_health(endpoints):
    """Test health endpoint."""
    result = await endpoints.health()
    
    assert "status" in result
    assert "timestamp" in result
    assert "uptime_hours" in result
    assert "error_rate" in result


@pytest.mark.asyncio
async def test_health_endpoints_readiness(endpoints):
    """Test readiness endpoint."""
    result = await endpoints.readiness()
    
    assert "status" in result
    assert "ready" in result
    assert "message" in result


@pytest.mark.asyncio
async def test_health_endpoints_liveness(endpoints):
    """Test liveness endpoint."""
    result = await endpoints.liveness()
    
    assert "status" in result
    assert "alive" in result
    assert result["alive"] is True


def test_health_endpoints_initialization():
    """Test HealthEndpoints without explicit checker."""
    endpoints = HealthEndpoints()
    
    assert endpoints.checker is not None
    assert isinstance(endpoints.checker, HealthChecker)
