"""Tests for API integration."""

import pytest
from core.api_integration import (
    APIIntegrationManager, APIEndpoint, HTTPMethod, APIResponse,
    APICallMetrics
)


class TestAPIEndpoint:
    """Test API endpoint configuration."""

    def test_endpoint_creation(self):
        """Test creating endpoint."""
        endpoint = APIEndpoint(
            url="https://api.example.com/users",
            method=HTTPMethod.GET
        )

        assert endpoint.url == "https://api.example.com/users"
        assert endpoint.method == HTTPMethod.GET
        assert endpoint.timeout_seconds == 30


class TestAPIResponse:
    """Test API response."""

    def test_response_success(self):
        """Test successful response."""
        response = APIResponse(status_code=200, data={"id": 1})

        assert response.is_success
        assert not response.is_error

    def test_response_error(self):
        """Test error response."""
        response = APIResponse(
            status_code=404,
            error="Not found"
        )

        assert not response.is_success
        assert response.is_error


class TestAPICallMetrics:
    """Test API metrics."""

    def test_record_call_success(self):
        """Test recording successful call."""
        metrics = APICallMetrics()
        metrics.record_call(100.0, success=True)

        assert metrics.total_calls == 1
        assert metrics.successful_calls == 1
        assert metrics.failed_calls == 0

    def test_record_call_failure(self):
        """Test recording failed call."""
        metrics = APICallMetrics()
        metrics.record_call(150.0, success=False)

        assert metrics.total_calls == 1
        assert metrics.successful_calls == 0
        assert metrics.failed_calls == 1

    def test_avg_response_time(self):
        """Test average response time calculation."""
        metrics = APICallMetrics()
        metrics.record_call(100.0, True)
        metrics.record_call(150.0, True)
        metrics.record_call(200.0, True)

        assert metrics.avg_response_time_ms == 150.0


class TestAPIIntegrationManager:
    """Test API integration manager."""

    @pytest.fixture
    def manager(self):
        """Create manager."""
        return APIIntegrationManager()

    def test_register_endpoint(self, manager):
        """Test registering endpoint."""
        endpoint = APIEndpoint(
            url="https://api.example.com/users",
            method=HTTPMethod.GET
        )
        manager.register_endpoint("users", endpoint)

        assert manager.get_endpoint("users") is not None

    def test_build_headers(self, manager):
        """Test building request headers."""
        endpoint = APIEndpoint(
            url="https://api.example.com/users",
            headers={"X-Custom": "value"},
            auth_token="token123"
        )

        headers = manager.build_headers(endpoint)

        assert "Authorization" in headers
        assert headers["Authorization"] == "Bearer token123"
        assert headers["X-Custom"] == "value"

    def test_prepare_request_get(self, manager):
        """Test preparing GET request."""
        endpoint = APIEndpoint(
            url="https://api.example.com/users",
            method=HTTPMethod.GET
        )

        request = manager.prepare_request(
            endpoint,
            params={"id": "123"}
        )

        assert request["method"] == "GET"
        assert request["params"] == {"id": "123"}

    def test_prepare_request_post(self, manager):
        """Test preparing POST request."""
        endpoint = APIEndpoint(
            url="https://api.example.com/users",
            method=HTTPMethod.POST
        )

        request = manager.prepare_request(
            endpoint,
            params={"name": "John"}
        )

        assert request["method"] == "POST"
        assert request["json"] == {"name": "John"}

    def test_create_response(self, manager):
        """Test creating response."""
        response = manager.create_response(
            200,
            data={"id": 1},
            error=None
        )

        assert response.status_code == 200
        assert response.data == {"id": 1}
        assert response.is_success

    def test_cache_response(self, manager):
        """Test caching response."""
        manager.cache_response("test_key", {"data": "value"})

        cached = manager.get_cached_response("test_key")
        assert cached == {"data": "value"}

    def test_cache_expiry(self, manager):
        """Test cache expiry."""
        manager.set_cache_ttl(1)
        manager.cache_response("test_key", {"data": "value"})

        import time
        time.sleep(2)

        cached = manager.get_cached_response("test_key")
        assert cached is None

    def test_clear_cache(self, manager):
        """Test clearing cache."""
        manager.cache_response("key1", {"data": "value1"})
        manager.cache_response("key2", {"data": "value2"})

        assert manager.get_cached_response("key1") is not None

        manager.clear_cache()

        assert manager.get_cached_response("key1") is None

    def test_validate_endpoint(self, manager):
        """Test endpoint validation."""
        valid = APIEndpoint(url="https://api.example.com")
        assert manager.validate_endpoint(valid)

        invalid_url = APIEndpoint(url="")
        assert not manager.validate_endpoint(invalid_url)

        invalid_timeout = APIEndpoint(
            url="https://api.example.com",
            timeout_seconds=-1
        )
        assert not manager.validate_endpoint(invalid_timeout)

    def test_build_url_with_params(self, manager):
        """Test building URL with parameters."""
        url = manager.build_url_with_params(
            "https://api.example.com/users",
            {"id": "1", "name": "John"}
        )

        assert "id=1" in url
        assert "name=John" in url
        assert "?" in url

    def test_get_metrics(self, manager):
        """Test getting metrics."""
        endpoint = APIEndpoint(url="https://api.example.com")
        manager.register_endpoint("test", endpoint)

        metrics = manager.get_metrics("test")

        assert metrics is not None
        assert metrics.total_calls == 0
