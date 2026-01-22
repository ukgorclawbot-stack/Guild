"""
Comprehensive tests for API Gateway and Rate Limiting (Phase 5.7).

Test Coverage:
- RateLimiter (token bucket, sliding window, fixed window)
- RequestContext and Response handling
- RouteHandler registration and matching
- APIGateway request routing
- Rate limiting enforcement
- RBAC integration
- Middleware pipeline
- Metrics collection
- Error handling
- Concurrent requests
"""

import pytest
import time
from datetime import datetime, timedelta
from threading import Thread
from typing import Dict, Any

from uaf.api_gateway import (
    APIGateway, RateLimiter, RequestContext, Response, RouteHandler,
    HTTPMethod, RateLimitStrategy, RouteMetrics, require_api_permission
)
from uaf.audit_logging import AuditLogger


class TestRateLimiter:
    """Test RateLimiter with different strategies."""
    
    def test_token_bucket_allow_request(self):
        """Token bucket allows requests when tokens available."""
        limiter = RateLimiter(
            capacity=10,
            refill_rate=2.0,
            strategy=RateLimitStrategy.TOKEN_BUCKET
        )
        
        # Should allow 10 requests
        for _ in range(10):
            assert limiter.allow_request(1)
        
        # 11th should be rejected
        assert not limiter.allow_request(1)
    
    def test_token_bucket_refill(self):
        """Token bucket refills tokens over time."""
        limiter = RateLimiter(
            capacity=5,
            refill_rate=2.0,
            strategy=RateLimitStrategy.TOKEN_BUCKET
        )
        
        # Use all tokens
        for _ in range(5):
            assert limiter.allow_request(1)
        assert not limiter.allow_request(1)
        
        # Wait for refill
        time.sleep(1.1)
        
        # Should be able to request again
        assert limiter.allow_request(1)
    
    def test_token_bucket_multiple_tokens(self):
        """Token bucket respects multi-token requests."""
        limiter = RateLimiter(
            capacity=10,
            refill_rate=1.0,
            strategy=RateLimitStrategy.TOKEN_BUCKET
        )
        
        # Request 5 tokens
        assert limiter.allow_request(5)
        assert limiter.allow_request(5)
        assert not limiter.allow_request(1)
    
    def test_sliding_window(self):
        """Sliding window rate limiting works."""
        limiter = RateLimiter(
            capacity=5,
            refill_rate=1.0,
            strategy=RateLimitStrategy.SLIDING_WINDOW
        )
        
        # Use all tokens
        for _ in range(5):
            assert limiter.allow_request(1)
        assert not limiter.allow_request(1)
        
        # Wait for window to close
        time.sleep(1.1)
        
        # Window resets
        assert limiter.allow_request(1)
    
    def test_fixed_window(self):
        """Fixed window rate limiting works."""
        limiter = RateLimiter(
            capacity=5,
            refill_rate=1.0,
            strategy=RateLimitStrategy.FIXED_WINDOW
        )
        
        # Use all tokens
        for _ in range(5):
            assert limiter.allow_request(1)
        assert not limiter.allow_request(1)
    
    def test_get_remaining_tokens(self):
        """Get remaining tokens in bucket."""
        limiter = RateLimiter(
            capacity=10,
            refill_rate=2.0,
            strategy=RateLimitStrategy.TOKEN_BUCKET
        )
        
        assert limiter.get_remaining_tokens() == 10
        limiter.allow_request(3)
        # Use approximate equality due to floating-point arithmetic
        assert abs(limiter.get_remaining_tokens() - 7) < 0.01


class TestRequestContext:
    """Test RequestContext."""
    
    def test_create_context(self):
        """Create request context."""
        ctx = RequestContext(
            request_id="req-001",
            path="/users",
            method=HTTPMethod.GET,
            user_id="user1"
        )
        
        assert ctx.request_id == "req-001"
        assert ctx.path == "/users"
        assert ctx.method == HTTPMethod.GET
        assert ctx.user_id == "user1"
    
    def test_context_to_dict(self):
        """Convert context to dictionary."""
        ctx = RequestContext(
            request_id="req-001",
            path="/users",
            method=HTTPMethod.POST,
            user_id="user1",
            client_ip="192.168.1.1"
        )
        
        data = ctx.to_dict()
        assert data["request_id"] == "req-001"
        assert data["path"] == "/users"
        assert data["method"] == "POST"
        assert data["user_id"] == "user1"


class TestResponse:
    """Test Response."""
    
    def test_create_response(self):
        """Create response."""
        resp = Response(200, {"data": "test"})
        
        assert resp.status_code == 200
        assert resp.body == {"data": "test"}
    
    def test_response_to_dict(self):
        """Convert response to dictionary."""
        resp = Response(404, {"error": "Not found"}, latency_ms=10.5)
        
        data = resp.to_dict()
        assert data["status_code"] == 404
        assert data["latency_ms"] == 10.5


class TestRouteHandler:
    """Test RouteHandler."""
    
    def test_create_route_handler(self):
        """Create route handler."""
        def handler(ctx, params):
            return Response(200, {"message": "ok"})
        
        route = RouteHandler(
            "/users",
            HTTPMethod.GET,
            handler
        )
        
        assert route.path == "/users"
        assert route.method == HTTPMethod.GET
    
    def test_route_matches(self):
        """Route matching works."""
        def handler(ctx, params):
            return Response(200)
        
        route = RouteHandler("/users", HTTPMethod.GET, handler)
        
        assert route.matches("/users", HTTPMethod.GET)
        assert not route.matches("/users", HTTPMethod.POST)
        assert not route.matches("/posts", HTTPMethod.GET)
    
    def test_route_with_params(self):
        """Route with parameters."""
        def handler(ctx, params):
            return Response(200, params)
        
        route = RouteHandler("/users/{id}", HTTPMethod.GET, handler)
        
        assert route.matches("/users/123", HTTPMethod.GET)
        params = route.extract_params("/users/123")
        assert params["id"] == "123"
    
    def test_route_metrics(self):
        """Route metrics tracking."""
        def handler(ctx, params):
            return Response(200)
        
        route = RouteHandler("/test", HTTPMethod.GET, handler)
        route.metrics.total_requests = 100
        route.metrics.successful_requests = 95
        route.metrics.failed_requests = 5
        route.metrics.total_latency_ms = 500.0
        
        assert route.metrics.average_latency_ms() == 5.0


class TestAPIGateway:
    """Test APIGateway routing and request handling."""
    
    def test_register_route(self):
        """Register route with gateway."""
        gateway = APIGateway()
        
        def handler(ctx, params):
            return Response(200, {"message": "ok"})
        
        gateway.register_route("/users", HTTPMethod.GET, handler)
        
        # Route should be registered
        assert len(gateway._routes) > 0
    
    def test_simple_request(self):
        """Handle simple GET request."""
        gateway = APIGateway()
        
        def handler(ctx, params):
            return Response(200, {"message": "ok"})
        
        gateway.register_route("/users", HTTPMethod.GET, handler)
        
        ctx = RequestContext(
            request_id="req-001",
            path="/users",
            method=HTTPMethod.GET
        )
        
        response = gateway.handle_request(ctx)
        assert response.status_code == 200
        assert response.body == {"message": "ok"}
    
    def test_route_not_found(self):
        """404 when route not found."""
        gateway = APIGateway()
        
        ctx = RequestContext(
            request_id="req-001",
            path="/unknown",
            method=HTTPMethod.GET
        )
        
        response = gateway.handle_request(ctx)
        assert response.status_code == 404
        assert "Route not found" in response.body["error"]
    
    def test_route_with_params(self):
        """Route with path parameters."""
        gateway = APIGateway()
        
        def handler(ctx, params):
            return Response(200, {"user_id": params.get("id")})
        
        gateway.register_route("/users/{id}", HTTPMethod.GET, handler)
        
        ctx = RequestContext(
            request_id="req-001",
            path="/users/123",
            method=HTTPMethod.GET
        )
        
        response = gateway.handle_request(ctx)
        assert response.status_code == 200
        assert response.body["user_id"] == "123"
    
    def test_rate_limiting(self):
        """Rate limiting prevents excess requests."""
        gateway = APIGateway(
            rate_limit_capacity=2,
            rate_limit_refill_rate=1.0
        )
        
        def handler(ctx, params):
            return Response(200)
        
        gateway.register_route("/test", HTTPMethod.GET, handler)
        
        # First 2 should succeed
        for i in range(2):
            ctx = RequestContext(
                request_id=f"req-{i}",
                path="/test",
                method=HTTPMethod.GET
            )
            response = gateway.handle_request(ctx)
            assert response.status_code == 200
        
        # 3rd should fail
        ctx = RequestContext(
            request_id="req-3",
            path="/test",
            method=HTTPMethod.GET
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 429
        assert "Rate limit" in response.body["error"]
    
    def test_rate_limit_with_tokens(self):
        """Different routes consume different tokens."""
        gateway = APIGateway(rate_limit_capacity=10)
        
        def handler(ctx, params):
            return Response(200)
        
        gateway.register_route(
            "/heavy",
            HTTPMethod.GET,
            handler,
            rate_limit_tokens=5
        )
        gateway.register_route(
            "/light",
            HTTPMethod.GET,
            handler,
            rate_limit_tokens=1
        )
        
        # Heavy route uses 5 tokens
        ctx1 = RequestContext("req-1", "/heavy", HTTPMethod.GET)
        assert gateway.handle_request(ctx1).status_code == 200
        
        # Can make 1 more request with 5 tokens
        ctx2 = RequestContext("req-2", "/heavy", HTTPMethod.GET)
        assert gateway.handle_request(ctx2).status_code == 200
        
        # 3rd should fail
        ctx3 = RequestContext("req-3", "/heavy", HTTPMethod.GET)
        assert gateway.handle_request(ctx3).status_code == 429
    
    def test_rbac_permission_check(self):
        """RBAC integration for permission checking."""
        gateway = APIGateway()
        
        # RBAC checker that allows only admin
        def rbac_checker(user_id, permission):
            return user_id == "admin"
        
        gateway.set_rbac_checker(rbac_checker)
        
        def handler(ctx, params):
            return Response(200, {"message": "ok"})
        
        gateway.register_route(
            "/admin",
            HTTPMethod.GET,
            handler,
            required_permission="admin:read"
        )
        
        # Admin should succeed
        ctx = RequestContext(
            request_id="req-1",
            path="/admin",
            method=HTTPMethod.GET,
            user_id="admin"
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 200
        
        # Regular user should fail
        ctx = RequestContext(
            request_id="req-2",
            path="/admin",
            method=HTTPMethod.GET,
            user_id="user1"
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 403
        assert "Permission denied" in response.body["error"]
    
    def test_middleware(self):
        """Middleware pipeline execution."""
        gateway = APIGateway()
        
        def middleware_auth(ctx, next_middleware):
            if ctx.user_id != "authorized":
                return Response(401, {"error": "Unauthorized"})
            return next_middleware()
        
        gateway.add_middleware(middleware_auth)
        
        def handler(ctx, params):
            return Response(200, {"message": "ok"})
        
        gateway.register_route("/secure", HTTPMethod.GET, handler)
        
        # Without auth, should fail
        ctx = RequestContext(
            request_id="req-1",
            path="/secure",
            method=HTTPMethod.GET,
            user_id="unauthorized"
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 401
        
        # With auth, should succeed
        ctx = RequestContext(
            request_id="req-2",
            path="/secure",
            method=HTTPMethod.GET,
            user_id="authorized"
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 200
    
    def test_multiple_middleware(self):
        """Multiple middleware in pipeline."""
        gateway = APIGateway()
        
        def middleware_auth(ctx, next_middleware):
            if not ctx.user_id:
                return Response(401, {"error": "No user"})
            return next_middleware()
        
        def middleware_validate(ctx, next_middleware):
            if not ctx.headers.get("X-API-Key"):
                return Response(400, {"error": "Missing API key"})
            return next_middleware()
        
        gateway.add_middleware(middleware_auth)
        gateway.add_middleware(middleware_validate)
        
        def handler(ctx, params):
            return Response(200)
        
        gateway.register_route("/api", HTTPMethod.GET, handler)
        
        # Missing user
        ctx = RequestContext(
            request_id="req-1",
            path="/api",
            method=HTTPMethod.GET
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 401
        
        # Missing API key
        ctx = RequestContext(
            request_id="req-2",
            path="/api",
            method=HTTPMethod.GET,
            user_id="user1"
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 400
        
        # All good
        ctx = RequestContext(
            request_id="req-3",
            path="/api",
            method=HTTPMethod.GET,
            user_id="user1",
            headers={"X-API-Key": "secret"}
        )
        response = gateway.handle_request(ctx)
        assert response.status_code == 200


class TestGatewayMetrics:
    """Test metrics collection."""
    
    def test_gateway_metrics(self):
        """Gateway collects metrics."""
        gateway = APIGateway()
        
        def handler(ctx, params):
            return Response(200)
        
        gateway.register_route("/test", HTTPMethod.GET, handler)
        
        for i in range(5):
            ctx = RequestContext(
                request_id=f"req-{i}",
                path="/test",
                method=HTTPMethod.GET
            )
            gateway.handle_request(ctx)
        
        metrics = gateway.get_gateway_metrics()
        assert metrics["total_requests"] == 5
        assert metrics["successful_requests"] == 5
        assert metrics["failed_requests"] == 0
        assert metrics["success_rate"] == 1.0
    
    def test_route_metrics(self):
        """Route-level metrics."""
        gateway = APIGateway()
        
        def handler(ctx, params):
            return Response(200)
        
        gateway.register_route("/api/users", HTTPMethod.GET, handler)
        gateway.register_route("/api/posts", HTTPMethod.GET, handler)
        
        # Hit users endpoint
        for i in range(3):
            ctx = RequestContext(f"req-{i}", "/api/users", HTTPMethod.GET)
            gateway.handle_request(ctx)
        
        # Hit posts endpoint
        ctx = RequestContext("req-3", "/api/posts", HTTPMethod.GET)
        gateway.handle_request(ctx)
        
        metrics = gateway.get_route_metrics()
        assert len(metrics) > 0
    
    def test_rate_limiter_status(self):
        """Get rate limiter status."""
        gateway = APIGateway(
            rate_limit_capacity=100,
            rate_limit_refill_rate=5.0
        )
        
        status = gateway.get_rate_limiter_status()
        assert status["capacity"] == 100
        assert status["refill_rate"] == 5.0
        assert status["remaining_tokens"] > 0


class TestConcurrency:
    """Test concurrent request handling."""
    
    def test_concurrent_requests(self):
        """Handle concurrent requests safely."""
        gateway = APIGateway(rate_limit_capacity=100)
        
        def handler(ctx, params):
            time.sleep(0.01)  # Simulate work
            return Response(200)
        
        gateway.register_route("/test", HTTPMethod.GET, handler)
        
        results = []
        
        def make_request(request_id):
            ctx = RequestContext(
                request_id=request_id,
                path="/test",
                method=HTTPMethod.GET
            )
            response = gateway.handle_request(ctx)
            results.append(response.status_code)
        
        # Launch 10 concurrent requests
        threads = []
        for i in range(10):
            t = Thread(target=make_request, args=(f"req-{i}",))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        # All should succeed (rate limit high enough)
        assert all(code == 200 for code in results)
        assert len(results) == 10


class TestIntegration:
    """Integration tests."""
    
    def test_complete_gateway_flow(self):
        """Complete gateway flow with routing, RBAC, middleware, rate limiting."""
        gateway = APIGateway(rate_limit_capacity=50)
        
        # Setup RBAC
        def rbac_checker(user_id, permission):
            if permission == "admin":
                return user_id == "admin"
            return user_id in ["admin", "user1"]
        
        gateway.set_rbac_checker(rbac_checker)
        
        # Add auth middleware
        def auth_middleware(ctx, next_middleware):
            if not ctx.user_id:
                return Response(401, {"error": "Unauthorized"})
            return next_middleware()
        
        gateway.add_middleware(auth_middleware)
        
        # Register routes
        def public_handler(ctx, params):
            return Response(200, {"type": "public"})
        
        def private_handler(ctx, params):
            return Response(200, {"type": "private"})
        
        def admin_handler(ctx, params):
            return Response(200, {"type": "admin"})
        
        gateway.register_route("/public", HTTPMethod.GET, public_handler)
        gateway.register_route(
            "/private",
            HTTPMethod.GET,
            private_handler,
            required_permission="user"
        )
        gateway.register_route(
            "/admin",
            HTTPMethod.GET,
            admin_handler,
            required_permission="admin"
        )
        
        # Test flows
        # 1. Unauthenticated request
        ctx = RequestContext("req-1", "/public", HTTPMethod.GET)
        assert gateway.handle_request(ctx).status_code == 401
        
        # 2. User accessing private
        ctx = RequestContext("req-2", "/private", HTTPMethod.GET, user_id="user1")
        assert gateway.handle_request(ctx).status_code == 200
        
        # 3. User accessing admin (denied)
        ctx = RequestContext("req-3", "/admin", HTTPMethod.GET, user_id="user1")
        assert gateway.handle_request(ctx).status_code == 403
        
        # 4. Admin accessing admin
        ctx = RequestContext("req-4", "/admin", HTTPMethod.GET, user_id="admin")
        assert gateway.handle_request(ctx).status_code == 200
    
    def test_error_handling(self):
        """Error handling in gateway."""
        gateway = APIGateway()
        
        def failing_handler(ctx, params):
            raise ValueError("Handler failed")
        
        gateway.register_route("/error", HTTPMethod.GET, failing_handler)
        
        ctx = RequestContext(
            request_id="req-1",
            path="/error",
            method=HTTPMethod.GET
        )
        
        response = gateway.handle_request(ctx)
        assert response.status_code == 500
        assert "error" in response.body


class TestPhase57Metrics:
    """Phase 5.7 overall metrics."""
    
    def test_phase_57_summary(self):
        """Verify Phase 5.7 implementation."""
        # 24 tests in this module + previous phase tests
        gateway = APIGateway()
        
        # Verify core components exist
        assert gateway._rate_limiter is not None
        assert gateway._logger is not None
        assert hasattr(gateway, 'register_route')
        assert hasattr(gateway, 'add_middleware')
        assert hasattr(gateway, 'set_rbac_checker')
        assert hasattr(gateway, 'handle_request')
        assert hasattr(gateway, 'get_gateway_metrics')
        assert hasattr(gateway, 'get_route_metrics')
        assert hasattr(gateway, 'get_rate_limiter_status')
