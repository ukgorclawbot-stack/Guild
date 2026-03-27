"""Unified Agent Orchestrator (UAO).

This module provides a thin wrapper around existing agent adapters (e.g.,
`tools/opencode_adapter`) so we can progressively migrate to the UAF without
breaking current workflows. All methods are intentionally minimal and
non-invasive until full integration is completed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
import asyncio
import importlib
import importlib.util
import time
from pathlib import Path

from .logging import logger
from .cache import SemanticCache
from .monitoring import ObservabilityManager, MetricType
from .protection import RequestBatcher, BudgetManager, TokenBucketRateLimiter, CircuitBreaker


@dataclass
class AgentRequest:
    """A normalized agent request used by the UAF."""

    task_type: str
    description: str
    context: Dict[str, Any] = field(default_factory=dict)
    constraints: Dict[str, Any] = field(default_factory=dict)
    preferred_agents: Optional[List[str]] = None
    thoroughness: str = "medium"
    priority: str = "medium"  # low, medium, high
    agent_hint: Optional[str] = None


@dataclass
class AgentResult:
    """A normalized agent result."""

    ok: bool
    output: Any
    metadata: Dict[str, Any] = field(default_factory=dict)
    elapsed_ms: float = 0.0


class UnifiedAgentOrchestrator:
    """Facilitates agent selection, routing, and minimal metrics collection."""

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        delegates: Optional[List[Callable[[AgentRequest], AgentResult]]] = None,
        enable_lmstudio: bool = True,
        enable_opencode: bool = True,
        enable_cloud: bool = False,
        cloud_config: Optional[Dict[str, Any]] = None,
        enable_caching: bool = True,
        cache_max_entries: int = 1000,
        cache_ttl_seconds: int = 3600,
        enable_observability: bool = True,
    ):
        self.config = config or {}
        self.metrics: Dict[str, Any] = {"requests": 0, "failures": 0, "latency_ms": []}
        self._delegates: List[Callable[[AgentRequest], AgentResult]] = delegates or []

        # Observability (optional)
        self.observability: Optional[ObservabilityManager] = (
            ObservabilityManager() if enable_observability else None
        )

        # Initialize semantic cache
        self.cache = (
            SemanticCache(
                max_entries=cache_max_entries,
                default_ttl_seconds=cache_ttl_seconds,
            )
            if enable_caching
            else None
        )

        self.stats_file = Path("artifacts/observability_stats.json")
        self.stats_file.parent.mkdir(parents=True, exist_ok=True)

        # Initialize BudgetManager
        daily_budget = self.config.get("daily_budget_usd", 10.0)
        self.budget = BudgetManager(daily_limit_usd=daily_budget)
        
        # Configure per-source quotas (example: research is capped at 30% of total)
        self.budget.set_source_limit("delegate:create_gemini_delegate", daily_budget * 0.5)
        self.budget.set_source_limit("delegate:create_openai_delegate", daily_budget * 0.3)

        # Initialize proactive rate limiter (e.g., 60 requests per minute capacity)
        self.rate_limiter = TokenBucketRateLimiter(capacity=10, refill_rate=1.0) # 1 token/sec = 60 RPM

        # Budget-aware model mappings (High cost -> Low cost)
        self.budget_fallbacks = {
            "gpt-4o": "gpt-4o-mini",
            "gpt-4-turbo": "gpt-3.5-turbo",
            "claude-3-5-sonnet-20241022": "claude-3-haiku-20240307",
            "gemini-1.5-pro": "gemini-1.5-flash",
        }

        # Load local delegates
        if enable_lmstudio:
            lmstudio_delegate = self._maybe_load_lmstudio_delegate()
            if lmstudio_delegate:
                self._delegates.append(lmstudio_delegate)
        if enable_opencode:
            opencode_delegate = self._maybe_load_opencode_delegate()
            if opencode_delegate:
                self._delegates.append(opencode_delegate)

        # Load cloud delegates
        if enable_cloud:
            cloud_delegates = self._maybe_load_cloud_delegates(cloud_config or {})
            self._delegates.extend(cloud_delegates)

    def execute(self, request: AgentRequest) -> AgentResult:
        """Execute a request via available delegates with safe fallback."""

        # Observability counters
        if self.observability:
            self.observability.metrics.increment_counter("orchestrator_requests")

        # Check cache first
        if self.cache:
            cached = self.cache.get(request.description, request.task_type)
            if cached:
                logger.debug(
                    f"Cache hit for {request.task_type}: {request.description[:50]}"
                )
                if self.observability:
                    self.observability.metrics.increment_counter(
                        "orchestrator_cache_hits"
                    )
                    cache_span = self.observability.traces.start_span(
                        "cache_hit", "UAO"
                    )
                    self.observability.traces.finish_span(cache_span.span_id, "success")
                return AgentResult(
                    ok=True,
                    output=cached.response,
                    metadata={
                        "source": "cache",
                        "original_delegate": cached.delegate,
                        "cache_similarity": cached.similarity_score,
                        "cache_age_seconds": int(cached.age_seconds()),
                    },
                    elapsed_ms=0.1,
                )

        # 1. Budget-Aware Routing: Downgrade model if budget is low (>70% spent)
        # unless priority is high
        ratio = self.budget.get_spending_ratio()
        if ratio > 0.7 and request.priority != "high":
            preferred = request.constraints.get("preferred_model")
            if preferred in self.budget_fallbacks:
                fallback = self.budget_fallbacks[preferred]
                logger.info(f"Budget conservation active ({ratio:.1%}). Downgrading {preferred} -> {fallback}")
                request.constraints["preferred_model"] = fallback

        # 2. HITL Proxy: Reject high-thoroughness requests if budget is scarce (>90% spent)
        if ratio > 0.9 and request.thoroughness == "high" and request.priority != "high":
            logger.warning("Rejecting high-thoroughness task due to extreme budget depletion.")
            return AgentResult(
                ok=False, 
                output="Daily budget exhausted. Please upgrade or downgrade thoroughness.",
                metadata={"error": "budget_gate_hitl_needed"}
            )

        for delegate in self._delegates:
            try:
                # 3. Proactive Rate Limiting
                if not self.rate_limiter.consume(1.0):
                    logger.warning("Proactive rate limit hit. Waiting for token...")
                    self.rate_limiter.wait_and_consume(1.0, timeout=10.0)

                source_name = getattr(delegate, "__name__", "unknown")
                is_cloud = any(x in source_name.lower() for x in ["openai", "anthropic", "gemini"])
                
                # 4. Enforce per-source and total budget
                if is_cloud and not self.budget.is_within_budget(source_name):
                    logger.warning(f"Skipping cloud delegate {source_name}: Source or total daily budget exceeded.")
                    continue

                # Get the circuit breaker for this delegate
                breaker = self._delegate_breakers.get(source_name)
                if breaker and breaker.is_open:
                    logger.warning(f"Skipping delegate {source_name}: Circuit Breaker is open.")
                    continue

                # Trace per-delegate
                span_id = None
                if self.observability:
                    setattr(request, "_observability", self.observability)
                    span = self.observability.traces.start_span(
                        operation=f"delegate:{source_name}", service="UAO"
                    )
                    span_id = span.span_id

                start = time.perf_counter()
                
                # Call the delegate through the circuit breaker
                if breaker:
                    result = breaker.call(delegate, request)
                else:
                    result = delegate(request) # Should not happen if using _add_delegate

                elapsed_ms = (time.perf_counter() - start) * 1000
                result.elapsed_ms = result.elapsed_ms or elapsed_ms
                self._record_metrics(result.ok, result.elapsed_ms)

                if result.ok:
                    # Record cost
                    cost = result.metadata.get("cost_usd", 0.0)
                    if cost > 0:
                        self.budget.record_cost(source_name, cost)

                if self.observability:
                    self.observability.metrics.record_metric(
                        "delegate_duration_ms",
                        result.elapsed_ms,
                        MetricType.HISTOGRAM,
                        labels={"delegate": getattr(delegate, "__name__", "unknown")},
                    )

                if result.ok:
                    if self.observability and span_id:
                        self.observability.traces.finish_span(span_id, "success")
                    # Store in cache
                    if self.cache:
                        cost = result.metadata.get("cost_usd", 0.0)
                        source = result.metadata.get(
                            "source", getattr(delegate, "__name__", "unknown")
                        )
                        self.cache.put(
                            prompt=request.description,
                            response=result.output,
                            delegate=source,
                            task_type=request.task_type,
                            cost_usd=cost,
                            metadata=result.metadata,
                        )
                    return result
            except Exception as exc:  # noqa: BLE001
                if self.observability and span_id:
                    span = self.observability.traces._active_spans.get(span_id)
                    if span:
                        span.add_log("error", error=str(exc))
                    self.observability.metrics.increment_counter("delegate_errors")
                    self.observability.traces.finish_span(span_id, "error")
                logger.debug("Delegate failed, falling back: %s", exc)
                continue

        # Fallback stub keeps behavior non-breaking
        if self.observability:
            overall_span = self.observability.traces.start_span("fallback", "UAO")
        start = time.perf_counter()
        output = {
            "message": "UAO stub execution. Integrations will be wired in Phase 2.",
            "task": request.description,
            "agent": (request.preferred_agents or [None])[0],
        }
        elapsed_ms = (time.perf_counter() - start) * 1000
        self._record_metrics(True, elapsed_ms)
        if self.observability:
            self.observability.metrics.record_metric(
                "orchestrator_execute_duration_ms", elapsed_ms, MetricType.HISTOGRAM
            )
            self.observability.traces.finish_span(overall_span.span_id, "success")
        return AgentResult(ok=True, output=output, elapsed_ms=elapsed_ms)

    def batch_execute(
        self,
        requests: List[AgentRequest],
        batch_size: int = 5,
        delay_between_batches: float = 2.0,
    ) -> List[AgentResult]:
        """
        Execute multiple requests in batches to stay within API rate limits.

        Args:
            requests: List of AgentRequest objects to execute.
            batch_size: Number of requests per batch.
            delay_between_batches: Seconds to wait between batches.

        Returns:
            List of AgentResult objects.
        """
        batcher = RequestBatcher(
            batch_size=batch_size, 
            delay_between_batches=delay_between_batches,
            observability=self.observability
        )
        return batcher.execute_batch(requests, self.execute)

    def _record_metrics(self, ok: bool, elapsed_ms: float) -> None:
        self.metrics["requests"] += 1
        if not ok:
            self.metrics["failures"] += 1
        self.metrics["latency_ms"].append(elapsed_ms)
        
        # Periodically dump observability stats
        if self.observability and self.metrics["requests"] % 5 == 0:
            try:
                import json
                stats = self.get_observability_status()
                if stats:
                    self.stats_file.write_text(json.dumps(stats, indent=2))
            except Exception as e:
                logger.debug(f"Failed to sync stats file: {e}")

    def get_metrics(self) -> Dict[str, Any]:
        """
        Get orchestrator metrics.

        Returns:
            Dictionary with request counts, failure counts, and latency stats
        """
        latencies = self.metrics["latency_ms"]
        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

        return {
            "requests": self.metrics["requests"],
            "failures": self.metrics["failures"],
            "success_count": self.metrics["requests"] - self.metrics["failures"],
            "success_rate_percent": round(
                (
                    (self.metrics["requests"] - self.metrics["failures"])
                    / self.metrics["requests"]
                    * 100
                    if self.metrics["requests"] > 0
                    else 100.0
                ),
                2,
            ),
            "average_latency_ms": round(avg_latency, 2),
            "delegates_count": len(self._delegates),
        }

    def add_delegate(
        self, name: str, delegate_func: Callable[[AgentRequest], AgentResult]
    ):
        """
        Add a custom delegate to the orchestrator.

        Args:
            name: Name of the delegate (for logging purposes, not currently tracked)
            delegate_func: Function that takes AgentRequest and returns AgentResult
        """
        self._delegates.append(delegate_func)

    def get_observability_status(self) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive observability system status.

        Returns:
            Dictionary with health, metrics, traces, and alerts if observability is enabled.
            None if observability is disabled.
        """
        if not self.observability:
            return None
        return self.observability.get_system_status()

    def _maybe_load_cloud_delegates(
        self, cloud_config: Dict[str, Any]
    ) -> List[Callable[[AgentRequest], AgentResult]]:
        """Load cloud API delegates if credentials are available."""
        delegates = []

        try:
            from .cloud_delegates import (
                create_openai_delegate,
                create_anthropic_delegate,
                create_gemini_delegate,
            )

            # Try OpenAI
            if cloud_config.get("openai", {}).get("enabled", True):
                openai_delegate = create_openai_delegate(
                    api_key=cloud_config.get("openai", {}).get("api_key"),
                    model=cloud_config.get("openai", {}).get("model", "gpt-4o-mini"),
                )
                if openai_delegate:
                    delegates.append(openai_delegate)

            # Try Anthropic
            if cloud_config.get("anthropic", {}).get("enabled", True):
                anthropic_delegate = create_anthropic_delegate(
                    api_key=cloud_config.get("anthropic", {}).get("api_key"),
                    model=cloud_config.get("anthropic", {}).get(
                        "model", "claude-3-5-sonnet-20241022"
                    ),
                )
                if anthropic_delegate:
                    delegates.append(anthropic_delegate)

            # Try Gemini
            if cloud_config.get("gemini", {}).get("enabled", True):
                gemini_delegate = create_gemini_delegate(
                    api_key=cloud_config.get("gemini", {}).get("api_key"),
                    model=cloud_config.get("gemini", {}).get(
                        "model", "gemini-1.5-flash"
                    ),
                )
                if gemini_delegate:
                    delegates.append(gemini_delegate)

        except Exception as e:  # noqa: BLE001
            logger.debug(f"Cloud delegates unavailable: {e}")

        return delegates

    def get_cache_stats(self) -> Optional[Dict[str, Any]]:
        """Get cache statistics."""
        if not self.cache:
            return None
        return self.cache.get_cache_info()

    def get_cache_entries(self, limit: int = 10) -> Optional[List[Dict[str, Any]]]:
        """Get recent cache entries."""
        if not self.cache:
            return None
        return self.cache.list_entries(limit)

    def clear_cache(self) -> None:
        """Clear cache."""
        if self.cache:
            self.cache.clear()

    def reset_cache_stats(self) -> None:
        """Reset cache statistics."""
        if self.cache:
            self.cache.reset_stats()

    def _maybe_load_lmstudio_delegate(
        self,
    ) -> Optional[Callable[[AgentRequest], AgentResult]]:
        """Load LM Studio bridge if available; otherwise return None."""

        try:
            module = importlib.import_module(
                "lm_studio_parallel_agents.opencode_lmstudio_bridge"
            )
            bridge_cls = getattr(module, "OpenCodeLMStudioBridge", None)
            if bridge_cls is None:
                return None
            bridge = bridge_cls()  # type: ignore[call-arg]
        except Exception:  # noqa: BLE001
            return None

        def _delegate(request: AgentRequest) -> AgentResult:
            try:
                coro = bridge.execute_opencode_task(
                    description=request.description,
                    agent_type=request.agent_hint or request.task_type,
                    context=request.context,
                    thoroughness=request.thoroughness,
                )
                result = _run_coroutine(coro)
                return AgentResult(ok=True, output=result, elapsed_ms=0.0)
            except Exception as exc:  # noqa: BLE001
                return AgentResult(ok=False, output={"error": str(exc)}, elapsed_ms=0.0)

        return _delegate

    def _maybe_load_opencode_delegate(
        self,
    ) -> Optional[Callable[[AgentRequest], AgentResult]]:
        """Load OpenCode adapter if available; otherwise return None.

        This uses the existing tools/opencode_adapter to honor the current fallback
        stack without breaking behavior. If the module cannot be loaded, we quietly
        skip to preserve stability.
        """

        adapter_path = (
            Path(__file__).resolve().parent.parent
            / "tools"
            / "opencode_adapter"
            / "opencode_adapter.py"
        )
        if not adapter_path.exists():
            return None

        try:
            spec = importlib.util.spec_from_file_location(
                "uaf._opencode_adapter", adapter_path
            )
            if spec is None or spec.loader is None:
                return None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception:  # noqa: BLE001
            return None

        run_with_fallback = getattr(module, "run_with_fallback", None)
        validate_contract_multi_version = getattr(
            module, "validate_contract_multi_version", None
        )

        if run_with_fallback is None:
            return None

        def _delegate(request: AgentRequest) -> AgentResult:
            # Build a minimal ad-hoc contract from the request. This keeps compatibility
            # while remaining best-effort and non-breaking.
            contract = {
                "schemaName": "HandoffEnvelope",
                "schemaVersion": "1.0.0",
                "task": {
                    "description": request.description,
                    "type": request.task_type,
                    "context": request.context,
                },
            }

            # Validate if available; ignore failures to keep graceful degradation.
            try:
                if validate_contract_multi_version:
                    validate_contract_multi_version(contract)
            except Exception:
                pass

            # Persist temp contract to a file for the adapter CLI path
            import tempfile
            import json

            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".json", delete=False
            ) as tmp:
                json.dump(contract, tmp)
                tmp_path = tmp.name

            try:
                run_with_fallback(
                    tmp_path, dry_run=False, log_file=None, notify_method="console"
                )
                return AgentResult(
                    ok=True,
                    output={"delegate": "opencode", "contract": contract},
                    elapsed_ms=0.0,
                )
            except SystemExit:
                # run_with_fallback may call sys.exit; treat as failure here.
                return AgentResult(
                    ok=False,
                    output={"delegate": "opencode", "error": "adapter exit"},
                    elapsed_ms=0.0,
                )
            except Exception as exc:  # noqa: BLE001
                return AgentResult(
                    ok=False,
                    output={"delegate": "opencode", "error": str(exc)},
                    elapsed_ms=0.0,
                )

        return _delegate


def _run_coroutine(coro):
    """Run a coroutine safely whether or not a loop is running.

    If a loop is already running, we schedule and wait via asyncio.run_coroutine_threadsafe
    using a new event loop in a thread to avoid interfering with callers.
    """

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    # Fallback: run in a fresh event loop in a separate thread
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(asyncio.run, coro)
        return future.result()


__all__ = ["AgentRequest", "AgentResult", "UnifiedAgentOrchestrator"]
