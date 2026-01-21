from __future__ import annotations

"""OpenTelemetry setup helpers for hub observability."""

import os

from loguru import logger

_otel_configured = False


def configure_otel(service_name: str = "aas-hub") -> bool:
    """Configure OpenTelemetry exporters and instrumentation when enabled."""
    global _otel_configured
    if _otel_configured:
        return True

    if os.getenv("AAS_OTEL_ENABLE", "false").lower() != "true":
        return False

    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
            OTLPSpanExporter,
        )
    except Exception as exc:
        logger.warning(f"OpenTelemetry unavailable: {exc}")
        return False

    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter()
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    _configure_requests()
    _otel_configured = True
    logger.info("OpenTelemetry configured")
    return True


def _configure_requests() -> None:
    """Enable requests instrumentation when available."""
    try:
        from opentelemetry.instrumentation.requests import RequestsInstrumentor

        RequestsInstrumentor().instrument()
    except Exception as exc:
        logger.warning(f"Requests instrumentation unavailable: {exc}")
