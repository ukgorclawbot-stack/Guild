#!/usr/bin/env python3
"""Minimal test coordinator with Prometheus metrics for monitoring validation.

This simulator exposes metrics on port 8000 at /metrics endpoint for testing
the Prometheus monitoring stack without needing the full Mesh Coordinator.

Usage:
    python test_coordinator.py
    # Then access:
    # - Metrics: http://localhost:8000/metrics
    # - Health: http://localhost:8000/health
"""

import asyncio
import os
import psutil
import random
import signal
import time
from datetime import datetime, timezone
from typing import Optional

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import Response
    import uvicorn

    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    print("ERROR: FastAPI not installed. Install with: pip install fastapi uvicorn")
    exit(1)

from core.mesh_metrics import init_metrics, get_metrics


# Global state for simulation
class SimulatorState:
    def __init__(self):
        self.entries = 42  # Initial entries
        self.providers = 12  # Initial providers
        self.capabilities = 8  # Initial capabilities
        self.error_rate = 0.0  # 0-1 range
        self.latency_boost = 0.0  # Add to latency
        self.is_healthy = True
        self.request_count = 0


app = FastAPI(title="Mesh Coordinator Test Simulator")
state = SimulatorState()
metrics = init_metrics()
process = psutil.Process()


def update_stats():
    """Update metrics from current state."""
    metrics.update_directory_stats(
        total_entries=state.entries,
        unique_providers=state.providers,
        unique_capabilities=state.capabilities,
    )
    metrics.set_service_up(state.is_healthy)
    metrics.update_memory(process.memory_info().rss)


@app.on_event("startup")
async def startup_event():
    """Initialize metrics on startup."""
    update_stats()
    print("[START] Test Coordinator started")
    print(f"   - Metrics: http://localhost:8000/metrics")
    print(f"   - Health: http://localhost:8000/health")
    print(f"   - Status: http://localhost:8000/status")


@app.get("/metrics")
async def metrics_endpoint() -> Response:
    """Expose Prometheus metrics."""
    update_stats()
    return Response(
        content=metrics.generate_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@app.get("/health")
async def health() -> dict:
    """Health check endpoint."""
    if not state.is_healthy:
        raise HTTPException(status_code=503, detail="Service unhealthy")
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/status")
async def status() -> dict:
    """Current status with simulator state."""
    return {
        "healthy": state.is_healthy,
        "entries": state.entries,
        "providers": state.providers,
        "capabilities": state.capabilities,
        "error_rate": state.error_rate,
        "latency_boost_ms": state.latency_boost * 1000,
        "uptime_seconds": time.time() - metrics._start_time.timestamp(),
    }


@app.get("/api/providers")
async def get_providers(capability_id: str = "test-capability") -> dict:
    """Simulate provider lookup."""
    state.request_count += 1

    # Simulate errors
    if random.random() < state.error_rate:
        metrics.record_error("lookup", "simulated_error")
        raise HTTPException(status_code=500, detail="Simulated error")

    # Simulate latency
    latency = 0.01 + state.latency_boost
    await asyncio.sleep(latency)
    metrics.record_request("lookup", "success", latency)

    return {
        "capability_id": capability_id,
        "providers": [
            {"provider_id": f"provider-{i}", "endpoint": f"localhost:{8000 + i}"}
            for i in range(state.providers)
        ],
    }


# --- Simulator Control Endpoints (for testing) ---


@app.post("/sim/crash")
async def crash_simulator():
    """Simulate service crash (becomes unhealthy)."""
    state.is_healthy = False
    metrics.set_service_up(False)
    return {"status": "crashed", "message": "Service marked as unhealthy"}


@app.post("/sim/recover")
async def recover_simulator():
    """Recover from crash."""
    state.is_healthy = True
    metrics.set_service_up(True)
    return {"status": "recovered"}


@app.post("/sim/high-latency")
async def set_high_latency(boost_ms: float = 500.0):
    """Simulate high latency by adding delay."""
    state.latency_boost = boost_ms / 1000.0
    return {"status": "set", "latency_boost_ms": boost_ms}


@app.post("/sim/reset-latency")
async def reset_latency():
    """Reset latency to normal."""
    state.latency_boost = 0.0
    return {"status": "reset"}


@app.post("/sim/high-error-rate")
async def set_error_rate(rate: float = 0.1):
    """Simulate high error rate (0-1)."""
    state.error_rate = max(0.0, min(1.0, rate))
    return {"status": "set", "error_rate": state.error_rate}


@app.post("/sim/reset-errors")
async def reset_errors():
    """Reset error rate to normal."""
    state.error_rate = 0.0
    return {"status": "reset"}


@app.post("/sim/clear-entries")
async def clear_entries():
    """Clear all directory entries."""
    state.entries = 0
    state.providers = 0
    state.capabilities = 0
    metrics.update_directory_stats(0, 0, 0)
    return {"status": "cleared"}


@app.post("/sim/reset-entries")
async def reset_entries():
    """Restore normal entry count."""
    state.entries = 42
    state.providers = 12
    state.capabilities = 8
    return {"status": "reset"}


@app.get("/sim/state")
async def get_sim_state() -> dict:
    """Get current simulator state (for testing scripts)."""
    return {
        "healthy": state.is_healthy,
        "entries": state.entries,
        "providers": state.providers,
        "capabilities": state.capabilities,
        "error_rate": state.error_rate,
        "latency_boost_ms": state.latency_boost * 1000,
        "request_count": state.request_count,
    }


def signal_handler(sig, frame):
    """Handle graceful shutdown."""
    print("\n[STOP] Shutting down...")
    exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal_handler)

    # Check if prometheus_client is installed
    try:
        import prometheus_client  # noqa
    except ImportError:
        print("ERROR: prometheus_client is required")
        print("Install with: pip install prometheus_client")
        exit(1)

    # Run server
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
    )
