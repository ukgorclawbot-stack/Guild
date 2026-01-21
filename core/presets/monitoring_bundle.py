"""
Monitoring preset bundle.

Shared helpers for Datadog logs, OpenTelemetry, and EventBus/NATS setup.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional

from loguru import logger

from core.event_bus import EventBus
from core.integrations.datadog import datadog_configured, send_datadog_log
from core.integrations.honeybadger import (
    honeybadger_configured,
    send_honeybadger_notice,
)
from core.observability import configure_otel


@dataclass
class MonitoringBundleContext:
    event_bus: EventBus


def create_context(
    event_bus: Optional[EventBus] = None,
    *,
    service: str = "aas-hub",
    instance_id: Optional[str] = None,
) -> MonitoringBundleContext:
    return MonitoringBundleContext(
        event_bus=event_bus or EventBus(service, instance_id)
    )


def configure_event_bus(
    context: MonitoringBundleContext,
    *,
    ws_manager: Optional[Any] = None,
    nats_url: Optional[str] = None,
    nats_subject: Optional[str] = None,
) -> EventBus:
    event_bus = context.event_bus
    event_bus.set_ws_manager(ws_manager)
    event_bus.configure_nats(url=nats_url, subject=nats_subject)
    return event_bus


def emit_event(
    context: MonitoringBundleContext,
    event_type: str,
    payload: Dict[str, Any],
    *,
    source_component: str = "hub",
    source_plugin: Optional[str] = None,
    severity: str = "info",
    trace_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
) -> None:
    context.event_bus.emit(
        event_type,
        payload,
        source_component=source_component,
        source_plugin=source_plugin,
        severity=severity,
        trace_id=trace_id,
        correlation_id=correlation_id,
    )


def configure_datadog(
    *,
    service: str = "aas-hub",
    tags: Optional[list[str]] = None,
) -> bool:
    if not datadog_configured():
        return False
    return send_datadog_log("Monitoring bundle initialized", service=service, tags=tags)


def configure_otel_export(service_name: str = "aas-hub") -> bool:
    return configure_otel(service_name)


def configure_honeybadger(
    *,
    service: str = "aas-hub",
    tags: Optional[list[str]] = None,
) -> bool:
    if not honeybadger_configured():
        return False
    context = {"service": service}
    return send_honeybadger_notice(
        "Monitoring bundle initialized",
        class_name="Info",
        context=context,
        tags=tags,
    )


def snapshot_monitoring_state() -> Dict[str, Any]:
    new_relic_key = (
        os.getenv("NEW_RELIC_API_KEY")
        or os.getenv("NRAK_API_KEY")
        or os.getenv("NODE.JS_LICENSE_KEY")
    )
    return {
        "datadog_configured": datadog_configured(),
        "honeybadger_configured": honeybadger_configured(),
        "otel_enabled": os.getenv("AAS_OTEL_ENABLE", "false").lower() == "true",
        "otel_exporter_endpoint": os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
        or os.getenv("AAS_OTEL_EXPORTER_ENDPOINT")
        or ("newrelic" if new_relic_key else None),
        "new_relic_configured": bool(new_relic_key),
        "nats_configured": bool(os.getenv("AAS_NATS_URL")),
    }
