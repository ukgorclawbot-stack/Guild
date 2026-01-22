"""
API Gateway for Unified Automation Framework.

Provides HTTP request routing, rate limiting, middleware pipeline,
and integration with RBAC for request-level access control.

Components:
- APIGateway: Main gateway with routing and middleware
- RateLimiter: Token bucket algorithm for rate limiting
- RequestContext: Request metadata and tracking
- RouteHandler: HTTP route definitions
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional, Any
from datetime import datetime, timedelta
import threading
import time
from functools import wraps
import json
import logging

from uaf.audit_logging import AuditLogger, AuditEventType


class HTTPMethod(Enum):
    """HTTP methods supported by the gateway."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


class RateLimitStrategy(Enum):
    """Rate limiting strategies."""
    TOKEN_BUCKET = "token_bucket"
    SLIDING_WINDOW = "sliding_window"
    FIXED_WINDOW = "fixed_window"


@dataclass
class RouteMetrics:
    """Metrics for a route."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_latency_ms: float = 0.0
    last_accessed: Optional[datetime] = None
    
    def average_latency_ms(self) -> float:
        """Get average latency in milliseconds."""
        if self.total_requests == 0:
            return 0.0
        return self.total_latency_ms / self.total_requests


@dataclass
class RequestContext:
    """Context for a gateway request."""
    request_id: str
    path: str
    method: HTTPMethod
    user_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    headers: Dict[str, str] = field(default_factory=dict)
    query_params: Dict[str, str] = field(default_factory=dict)
    body: Optional[str] = None
    client_ip: str = "127.0.0.1"
    required_permission: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert context to dictionary."""
        return {
            "request_id": self.request_id,
            "path": self.path,
            "method": self.method.value,
            "user_id": self.user_id,
            "timestamp": self.timestamp.isoformat(),
            "client_ip": self.client_ip,
            "required_permission": self.required_permission,
        }


@dataclass
class Response:
    """API response."""
    status_code: int
    body: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    latency_ms: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert response to dictionary."""
        return {
            "status_code": self.status_code,
            "body": self.body,
            "latency_ms": self.latency_ms,
        }


class RateLimiter:
    """Token bucket rate limiter."""
    
    def __init__(
        self,
        capacity: int,
        refill_rate: float,
        strategy: RateLimitStrategy = RateLimitStrategy.TOKEN_BUCKET
    ):
        """
        Initialize rate limiter.
        
        Args:
            capacity: Maximum tokens in bucket
            refill_rate: Tokens added per second
            strategy: Rate limiting strategy
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.strategy = strategy
        self._tokens = capacity
        self._last_refill = datetime.utcnow()
        self._lock = threading.RLock()
    
    def allow_request(self, tokens_required: int = 1) -> bool:
        """Check if request is allowed and consume tokens."""
        with self._lock:
            if self.strategy == RateLimitStrategy.TOKEN_BUCKET:
                return self._check_token_bucket(tokens_required)
            elif self.strategy == RateLimitStrategy.SLIDING_WINDOW:
                return self._check_sliding_window(tokens_required)
            else:  # FIXED_WINDOW
                return self._check_fixed_window(tokens_required)
    
    def _check_token_bucket(self, tokens_required: int) -> bool:
        """Token bucket algorithm."""
        now = datetime.utcnow()
        elapsed = (now - self._last_refill).total_seconds()
        
        # Add tokens based on elapsed time
        refill_tokens = elapsed * self.refill_rate
        self._tokens = min(self.capacity, self._tokens + refill_tokens)
        self._last_refill = now
        
        if self._tokens >= tokens_required:
            self._tokens -= tokens_required
            return True
        return False
    
    def _check_sliding_window(self, tokens_required: int) -> bool:
        """Sliding window algorithm (simplified)."""
        now = datetime.utcnow()
        elapsed = (now - self._last_refill).total_seconds()
        
        if elapsed >= 1.0:  # Window is 1 second
            self._tokens = self.capacity
            self._last_refill = now
        
        if self._tokens >= tokens_required:
            self._tokens -= tokens_required
            return True
        return False
    
    def _check_fixed_window(self, tokens_required: int) -> bool:
        """Fixed window algorithm."""
        now = datetime.utcnow()
        window_seconds = int(now.timestamp()) // 60  # 60-second window
        
        if not hasattr(self, '_window') or self._window != window_seconds:
            self._window = window_seconds
            self._tokens = self.capacity
        
        if self._tokens >= tokens_required:
            self._tokens -= tokens_required
            return True
        return False
    
    def get_remaining_tokens(self) -> float:
        """Get remaining tokens."""
        with self._lock:
            now = datetime.utcnow()
            elapsed = (now - self._last_refill).total_seconds()
            return min(
                self.capacity,
                self._tokens + (elapsed * self.refill_rate)
            )


class RouteHandler:
    """HTTP route handler."""
    
    def __init__(
        self,
        path: str,
        method: HTTPMethod,
        handler: Callable,
        required_permission: Optional[str] = None,
        rate_limit_tokens: int = 1
    ):
        """
        Initialize route handler.
        
        Args:
            path: Route path (supports wildcards like /users/{id})
            method: HTTP method
            handler: Callback function
            required_permission: RBAC permission required
            rate_limit_tokens: Tokens consumed per request
        """
        self.path = path
        self.method = method
        self.handler = handler
        self.required_permission = required_permission
        self.rate_limit_tokens = rate_limit_tokens
        self.metrics = RouteMetrics()
    
    def matches(self, path: str, method: HTTPMethod) -> bool:
        """Check if route matches path and method."""
        if self.method != method:
            return False
        
        # Simple pattern matching
        route_parts = self.path.split('/')
        path_parts = path.split('/')
        
        if len(route_parts) != len(path_parts):
            return False
        
        for route_part, path_part in zip(route_parts, path_parts):
            if route_part.startswith('{') and route_part.endswith('}'):
                continue  # Wildcard matches anything
            if route_part != path_part:
                return False
        
        return True
    
    def extract_params(self, path: str) -> Dict[str, str]:
        """Extract parameters from path."""
        params = {}
        route_parts = self.path.split('/')
        path_parts = path.split('/')
        
        for route_part, path_part in zip(route_parts, path_parts):
            if route_part.startswith('{') and route_part.endswith('}'):
                param_name = route_part[1:-1]
                params[param_name] = path_part
        
        return params


class APIGateway:
    """Main API Gateway."""
    
    def __init__(
        self,
        rate_limit_capacity: int = 100,
        rate_limit_refill_rate: float = 10.0,
        logger: Optional[AuditLogger] = None
    ):
        """
        Initialize API Gateway.
        
        Args:
            rate_limit_capacity: Token bucket capacity
            rate_limit_refill_rate: Tokens added per second
            logger: Optional audit logger
        """
        self._routes: Dict[str, List[RouteHandler]] = {}
        self._rate_limiter = RateLimiter(
            rate_limit_capacity,
            rate_limit_refill_rate
        )
        self._middleware: List[Callable] = []
        self._rbac_checker: Optional[Callable] = None
        self._logger = logger or AuditLogger()
        self._lock = threading.RLock()
        self._global_metrics = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "total_latency_ms": 0.0,
        }
    
    def register_route(
        self,
        path: str,
        method: HTTPMethod,
        handler: Callable,
        required_permission: Optional[str] = None,
        rate_limit_tokens: int = 1
    ) -> None:
        """
        Register a route handler.
        
        Args:
            path: Route path
            method: HTTP method
            handler: Handler function
            required_permission: RBAC permission required
            rate_limit_tokens: Tokens consumed
        """
        route_handler = RouteHandler(
            path,
            method,
            handler,
            required_permission,
            rate_limit_tokens
        )
        
        key = f"{method.value}:{path}"
        with self._lock:
            if key not in self._routes:
                self._routes[key] = []
            self._routes[key].append(route_handler)
        
        self._logger.log_event(
            AuditEventType.AUDIT_READ,
            actor="system",
            resource_id="route",
            resource_type="route",
            action="registered",
            status="success",
            details={"path": path, "method": method.value}
        )
    
    def add_middleware(self, middleware: Callable) -> None:
        """
        Add middleware to pipeline.
        
        Args:
            middleware: Middleware function(context, next) -> response
        """
        with self._lock:
            self._middleware.append(middleware)
    
    def set_rbac_checker(self, checker: Callable) -> None:
        """
        Set RBAC permission checker.
        
        Args:
            checker: Function(user_id, permission) -> bool
        """
        self._rbac_checker = checker
    
    def _find_route(
        self,
        path: str,
        method: HTTPMethod
    ) -> tuple[Optional[RouteHandler], Dict[str, str]]:
        """Find matching route and extract parameters."""
        with self._lock:
            for handlers in self._routes.values():
                for handler in handlers:
                    if handler.matches(path, method):
                        params = handler.extract_params(path)
                        return handler, params
        return None, {}
    
    def _execute_middleware(
        self,
        context: RequestContext,
        index: int = 0
    ) -> Optional[Response]:
        """Execute middleware pipeline."""
        if index >= len(self._middleware):
            return None
        
        def next_middleware() -> Optional[Response]:
            return self._execute_middleware(context, index + 1)
        
        try:
            return self._middleware[index](context, next_middleware)
        except Exception as e:
            self._logger.log_event(
                AuditEventType.AUDIT_DELETE,
                actor="middleware",
                resource_id="request",
                resource_type="request",
                action="failed",
                status="error",
                details={"error": str(e), "request_id": context.request_id}
            )
            return Response(500, {"error": "Middleware error"})
    
    def handle_request(
        self,
        context: RequestContext
    ) -> Response:
        """
        Handle incoming request.
        
        Args:
            context: Request context
            
        Returns:
            Response object
        """
        start_time = time.time()
        
        with self._lock:
            self._global_metrics["total_requests"] += 1
        
        try:
            # Check rate limiting
            route_handler, params = self._find_route(
                context.path,
                context.method
            )
            
            tokens_needed = 1
            if route_handler:
                tokens_needed = route_handler.rate_limit_tokens
            
            if not self._rate_limiter.allow_request(tokens_needed):
                latency_ms = (time.time() - start_time) * 1000
                with self._lock:
                    self._global_metrics["failed_requests"] += 1
                    self._global_metrics["total_latency_ms"] += latency_ms
                
                return Response(
                    429,
                    {
                        "error": "Rate limit exceeded",
                        "request_id": context.request_id
                    },
                    latency_ms=latency_ms
                )
            
            # Check RBAC if required
            if route_handler and route_handler.required_permission:
                if self._rbac_checker and context.user_id:
                    if not self._rbac_checker(
                        context.user_id,
                        route_handler.required_permission
                    ):
                        latency_ms = (time.time() - start_time) * 1000
                        with self._lock:
                            self._global_metrics["failed_requests"] += 1
                            self._global_metrics["total_latency_ms"] += latency_ms
                        
                        return Response(
                            403,
                            {
                                "error": "Permission denied",
                                "request_id": context.request_id
                            },
                            latency_ms=latency_ms
                        )
            
            # Execute middleware
            middleware_response = self._execute_middleware(context)
            if middleware_response:
                latency_ms = (time.time() - start_time) * 1000
                with self._lock:
                    self._global_metrics["failed_requests"] += 1
                    self._global_metrics["total_latency_ms"] += latency_ms
                middleware_response.latency_ms = latency_ms
                return middleware_response
            
            # Route not found
            if not route_handler:
                latency_ms = (time.time() - start_time) * 1000
                with self._lock:
                    self._global_metrics["failed_requests"] += 1
                    self._global_metrics["total_latency_ms"] += latency_ms
                
                return Response(
                    404,
                    {"error": "Route not found"},
                    latency_ms=latency_ms
                )
            
            # Execute handler
            response = route_handler.handler(context, params)
            
            # Update metrics
            latency_ms = (time.time() - start_time) * 1000
            with self._lock:
                self._global_metrics["successful_requests"] += 1
                self._global_metrics["total_latency_ms"] += latency_ms
                route_handler.metrics.total_requests += 1
                route_handler.metrics.successful_requests += 1
                route_handler.metrics.total_latency_ms += latency_ms
                route_handler.metrics.last_accessed = datetime.utcnow()
            
            response.latency_ms = latency_ms
            
            # Log successful request
            self._logger.log_event(
                AuditEventType.AUDIT_READ,
                actor=context.user_id or "anonymous",
                resource_id="api_request",
                resource_type="api_request",
                action="success",
                status="success",
                details={
                    "request_id": context.request_id,
                    "path": context.path,
                    "method": context.method.value,
                    "status": response.status_code,
                    "latency_ms": latency_ms,
                }
            )
            
            return response
            
        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            with self._lock:
                self._global_metrics["failed_requests"] += 1
                self._global_metrics["total_latency_ms"] += latency_ms
            
            self._logger.log_event(
                AuditEventType.AUDIT_DELETE,
                actor=context.user_id or "anonymous",
                resource_id="api_request",
                resource_type="api_request",
                action="error",
                status="error",
                details={
                    "request_id": context.request_id,
                    "error": str(e)
                }
            )
            
            return Response(500, {"error": str(e)}, latency_ms=latency_ms)
    
    def get_gateway_metrics(self) -> Dict[str, Any]:
        """Get gateway-wide metrics."""
        with self._lock:
            total_requests = self._global_metrics["total_requests"]
            total_latency = self._global_metrics["total_latency_ms"]
            
            return {
                "total_requests": total_requests,
                "successful_requests": self._global_metrics["successful_requests"],
                "failed_requests": self._global_metrics["failed_requests"],
                "success_rate": (
                    self._global_metrics["successful_requests"] / total_requests
                    if total_requests > 0 else 0.0
                ),
                "average_latency_ms": (
                    total_latency / total_requests
                    if total_requests > 0 else 0.0
                ),
            }
    
    def get_route_metrics(self) -> Dict[str, Dict[str, Any]]:
        """Get metrics for all routes."""
        result = {}
        with self._lock:
            for key, handlers in self._routes.items():
                for handler in handlers:
                    if handler.metrics.total_requests > 0:
                        result[key] = {
                            "total_requests": handler.metrics.total_requests,
                            "successful_requests": handler.metrics.successful_requests,
                            "failed_requests": handler.metrics.failed_requests,
                            "average_latency_ms": handler.metrics.average_latency_ms(),
                            "last_accessed": (
                                handler.metrics.last_accessed.isoformat()
                                if handler.metrics.last_accessed else None
                            ),
                        }
        return result
    
    def get_rate_limiter_status(self) -> Dict[str, Any]:
        """Get rate limiter status."""
        return {
            "capacity": self._rate_limiter.capacity,
            "refill_rate": self._rate_limiter.refill_rate,
            "remaining_tokens": self._rate_limiter.get_remaining_tokens(),
            "strategy": self._rate_limiter.strategy.value,
        }


def require_api_permission(*permissions: str):
    """
    Decorator for requiring API permissions (for reference/documentation).
    
    Note: RBAC enforcement is handled in the APIGateway.handle_request() method.
    This decorator is provided for inline documentation purposes.
    
    Args:
        *permissions: Required permissions
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(context: RequestContext, *args, **kwargs):
            # Permission checking is done at gateway level in handle_request()
            return func(context, *args, **kwargs)
        return wrapper
    return decorator
