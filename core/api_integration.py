"""API Integration - HTTP client for external API calls."""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from enum import Enum
from datetime import datetime, timedelta, timezone
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class HTTPMethod(Enum):
    """HTTP request methods."""

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"


@dataclass
class APIEndpoint:
    """API endpoint configuration."""

    url: str
    method: HTTPMethod = HTTPMethod.GET
    headers: Dict[str, str] = field(default_factory=dict)
    timeout_seconds: int = 30
    auth_token: Optional[str] = None
    retry_count: int = 3


@dataclass
class APIResponse:
    """Response from API call."""

    status_code: int
    data: Any = None
    headers: Dict[str, str] = field(default_factory=dict)
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=_utc_now)

    @property
    def is_success(self) -> bool:
        """Check if response was successful."""
        return 200 <= self.status_code < 300

    @property
    def is_error(self) -> bool:
        """Check if response was an error."""
        return self.status_code >= 400


@dataclass
class APICallMetrics:
    """Metrics for API calls."""

    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    avg_response_time_ms: float = 0.0
    last_call_time: Optional[datetime] = None
    response_times: List[float] = field(default_factory=list)

    def record_call(self, response_time_ms: float, success: bool):
        """Record API call metrics."""
        self.total_calls += 1
        if success:
            self.successful_calls += 1
        else:
            self.failed_calls += 1

        self.response_times.append(response_time_ms)
        if len(self.response_times) > 1000:
            self.response_times.pop(0)

        if self.response_times:
            self.avg_response_time_ms = sum(self.response_times) / len(
                self.response_times
            )

        self.last_call_time = _utc_now()


class APIIntegrationManager(LifecycleStateMixin):
    """Manage API integrations."""

    def __init__(self):
        """Initialize API manager."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.endpoints: Dict[str, APIEndpoint] = {}
        self.metrics: Dict[str, APICallMetrics] = {}
        self.cache: Dict[str, tuple] = {}  # (data, expiry_time)
        self.cache_ttl_seconds: int = 300
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        failed_calls = sum(m.failed_calls for m in self.metrics.values())
        health_status = HealthStatus.DEGRADED if failed_calls > 0 else HealthStatus.HEALTHY
        payload = (
            StatusPayloadBuilder(service_name="APIIntegrationManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("endpoint_count", len(self.endpoints))
            .with_metric("metrics_count", len(self.metrics))
            .with_metric("cache_entries", len(self.cache))
            .with_metric("failed_calls", failed_calls)
            .build()
        )
        payload["type"] = "APIIntegrationManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        failed_calls = sum(m.failed_calls for m in self.metrics.values())
        checks = {
            "endpoint_registry_accessible": isinstance(self.endpoints, dict),
            "metrics_registry_accessible": isinstance(self.metrics, dict),
            "cache_accessible": isinstance(self.cache, dict),
            "no_failed_calls": failed_calls == 0,
        }
        is_healthy = (
            checks["endpoint_registry_accessible"]
            and checks["metrics_registry_accessible"]
            and checks["cache_accessible"]
        )
        status = HealthStatus.HEALTHY if failed_calls == 0 else HealthStatus.DEGRADED
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"APIIntegrationManager managing {len(self.endpoints)} endpoint(s)",
            checks=checks,
        )

    def register_endpoint(self, name: str, endpoint: APIEndpoint):
        """Register API endpoint."""
        self.endpoints[name] = endpoint
        self.metrics[name] = APICallMetrics()

    def get_endpoint(self, name: str) -> Optional[APIEndpoint]:
        """Get endpoint by name."""
        return self.endpoints.get(name)

    def set_cache_ttl(self, ttl_seconds: int):
        """Set cache TTL."""
        self.cache_ttl_seconds = ttl_seconds

    def cache_response(self, key: str, data: Any):
        """Cache API response."""
        expiry_time = _utc_now() + timedelta(seconds=self.cache_ttl_seconds)
        self.cache[key] = (data, expiry_time)

    def get_cached_response(self, key: str) -> Optional[Any]:
        """Get cached response if still valid."""
        if key not in self.cache:
            return None

        data, expiry_time = self.cache[key]
        if _utc_now() > expiry_time:
            del self.cache[key]
            return None

        return data

    def clear_cache(self):
        """Clear all cached responses."""
        self.cache.clear()

    def build_headers(self, endpoint: APIEndpoint) -> Dict[str, str]:
        """Build request headers."""
        headers = endpoint.headers.copy()

        if endpoint.auth_token:
            headers["Authorization"] = f"Bearer {endpoint.auth_token}"

        if "Content-Type" not in headers:
            headers["Content-Type"] = "application/json"

        return headers

    def prepare_request(
        self, endpoint: APIEndpoint, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Prepare HTTP request."""
        request = {
            "method": endpoint.method.value,
            "url": endpoint.url,
            "headers": self.build_headers(endpoint),
            "timeout": endpoint.timeout_seconds,
        }

        if params:
            if endpoint.method == HTTPMethod.GET:
                request["params"] = params
            else:
                request["json"] = params

        return request

    def create_response(
        self, status_code: int, data: Any = None, error: Optional[str] = None
    ) -> APIResponse:
        """Create API response object."""
        return APIResponse(
            status_code=status_code, data=data, error=error, timestamp=_utc_now()
        )

    def get_metrics(self, endpoint_name: str) -> Optional[APICallMetrics]:
        """Get metrics for endpoint."""
        return self.metrics.get(endpoint_name)

    def get_all_metrics(self) -> Dict[str, APICallMetrics]:
        """Get metrics for all endpoints."""
        return self.metrics.copy()

    def validate_endpoint(self, endpoint: APIEndpoint) -> bool:
        """Validate endpoint configuration."""
        if not endpoint.url:
            return False
        if endpoint.timeout_seconds <= 0:
            return False
        if endpoint.retry_count < 0:
            return False
        return True

    def build_url_with_params(self, url: str, params: Dict[str, Any]) -> str:
        """Build URL with query parameters."""
        if not params:
            return url

        param_str = "&".join(f"{k}={v}" for k, v in params.items())
        separator = "&" if "?" in url else "?"
        return f"{url}{separator}{param_str}"
