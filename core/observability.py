from __future__ import annotations

"""OpenTelemetry setup helpers for hub observability."""

import os
from typing import Dict, Optional

from loguru import logger

_otel_configured = False


def _parse_otel_headers(raw: Optional[str]) -> Dict[str, str]:
    if not raw:
        return {}
    headers: Dict[str, str] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key:
            headers[key] = value
    return headers


def _resolve_otel_exporter() -> tuple[Optional[str], Dict[str, str]]:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or os.getenv(
        "AAS_OTEL_EXPORTER_ENDPOINT"
    )
    headers = _parse_otel_headers(
        os.getenv("OTEL_EXPORTER_OTLP_HEADERS")
        or os.getenv("AAS_OTEL_EXPORTER_HEADERS")
    )

    if endpoint:
        return endpoint, headers

    new_relic_key = (
        os.getenv("NEW_RELIC_API_KEY")
        or os.getenv("NRAK_API_KEY")
        or os.getenv("NODE.JS_LICENSE_KEY")
    )
    if new_relic_key:
        headers.setdefault("api-key", new_relic_key)
        return "https://otlp.nr-data.net:4317", headers

    return None, headers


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
    endpoint, headers = _resolve_otel_exporter()
    exporter_kwargs = {}
    if endpoint:
        exporter_kwargs["endpoint"] = endpoint
    if headers:
        exporter_kwargs["headers"] = headers
    exporter = OTLPSpanExporter(**exporter_kwargs)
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
