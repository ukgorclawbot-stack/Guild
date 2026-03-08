#!/usr/bin/env python3
"""Bootstrap Grafana dashboard for omnidirectional discovery monitoring."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _panel(
    panel_id: int,
    title: str,
    expr: str,
    *,
    x: int,
    y: int,
    w: int,
    h: int,
    panel_type: str = "timeseries",
    unit: str = "short",
    legend: str | None = None,
) -> dict[str, Any]:
    target: dict[str, Any] = {"expr": expr, "refId": "A"}
    if legend:
        target["legendFormat"] = legend
    return {
        "id": panel_id,
        "title": title,
        "type": panel_type,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "datasource": {"type": "prometheus", "uid": "${DS_PROMETHEUS}"},
        "targets": [target],
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "color": {"mode": "palette-classic"},
            },
            "overrides": [],
        },
        "options": {
            "legend": {
                "displayMode": "list",
                "placement": "bottom",
                "showLegend": True,
            }
        },
    }


def build_dashboard_payload() -> dict[str, Any]:
    generated = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    panels = [
        _panel(
            1,
            "Work Packet Events / 5m",
            "sum(rate(work_packet_events_total[5m]))",
            x=0,
            y=0,
            w=6,
            h=4,
            panel_type="stat",
            unit="ops",
        ),
        _panel(
            2,
            "Patterns Detected / 1h",
            "sum(increase(incident_patterns_detected_total[1h]))",
            x=6,
            y=0,
            w=6,
            h=4,
            panel_type="stat",
            unit="short",
        ),
        _panel(
            3,
            "Critical Patterns / 1h",
            "sum(increase(incident_patterns_critical_total[1h]))",
            x=12,
            y=0,
            w=6,
            h=4,
            panel_type="stat",
            unit="short",
        ),
        _panel(
            4,
            "Flywheel Cycles / 24h",
            "sum(increase(flywheel_cycles_completed_total[24h]))",
            x=18,
            y=0,
            w=6,
            h=4,
            panel_type="stat",
            unit="short",
        ),
        _panel(
            5,
            "Event Mix by Type",
            "sum by (event_type) (increase(work_packet_events_total[1h]))",
            x=0,
            y=4,
            w=12,
            h=8,
            panel_type="timeseries",
            unit="short",
            legend="{{event_type}}",
        ),
        _panel(
            6,
            "Pattern Severity Trend",
            "max_over_time(incident_pattern_severity_score[1h])",
            x=12,
            y=4,
            w=12,
            h=8,
            panel_type="timeseries",
            unit="percentunit",
        ),
        _panel(
            7,
            "Flywheel Effectiveness",
            "avg_over_time(flywheel_effectiveness_score[24h])",
            x=0,
            y=12,
            w=12,
            h=8,
            panel_type="timeseries",
            unit="percentunit",
        ),
        _panel(
            8,
            "Routing Confidence (P50/P95)",
            "histogram_quantile(0.50, sum(rate(routing_confidence_bucket[5m])) by (le)) or histogram_quantile(0.95, sum(rate(routing_confidence_bucket[5m])) by (le))",
            x=12,
            y=12,
            w=12,
            h=8,
            panel_type="timeseries",
            unit="percentunit",
        ),
    ]

    return {
        "dashboard": {
            "title": "Omnidirectional Intelligence",
            "uid": "omnidirectional-intelligence",
            "version": 1,
            "timezone": "browser",
            "editable": True,
            "graphTooltip": 1,
            "time": {"from": "now-24h", "to": "now"},
            "refresh": "30s",
            "tags": ["omnidirectional", "lane-b", "lane-c", "lane-d", "reliability"],
            "templating": {
                "list": [
                    {
                        "name": "DS_PROMETHEUS",
                        "type": "datasource",
                        "query": "prometheus",
                        "refresh": 1,
                    }
                ]
            },
            "annotations": {
                "list": [
                    {
                        "builtIn": 1,
                        "datasource": "-- Grafana --",
                        "enable": True,
                        "hide": True,
                        "iconColor": "rgba(0, 211, 255, 1)",
                        "name": "Annotations & Alerts",
                        "type": "dashboard",
                    }
                ]
            },
            "panels": panels,
            "description": f"Generated at {generated}",
        },
        "overwrite": True,
    }


def bootstrap_dashboard(output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = build_dashboard_payload()
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bootstrap omnidirectional Grafana dashboard")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("monitoring/grafana/dashboards/omnidirectional-intelligence.json"),
        help="Dashboard JSON output path",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    path = bootstrap_dashboard(args.output)
    print(json.dumps({"dashboard": str(path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
