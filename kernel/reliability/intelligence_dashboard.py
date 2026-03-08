"""
Intelligence Dashboard Generator - Phase 3.6.6

Generates Grafana dashboard JSON for autonomous decision visualization:
- Real-time decision timeline
- Prediction accuracy metrics
- Execution success rates
- SLO breach prevention statistics
- Remediation impact analysis
- Model performance tracking
"""

import json
from typing import Dict, Any, List
from dataclasses import dataclass
from datetime import datetime, timezone

@dataclass
class GrafanaPanel:
    """Represents a Grafana dashboard panel."""
    title: str
    panel_id: int
    grid_position: Dict[str, int]
    data_source: str
    targets: List[Dict[str, Any]]
    options: Dict[str, Any]
    field_config: Dict[str, Any]


class IntelligenceDashboardGenerator:
    """Generate Grafana dashboard for autonomous system intelligence."""

    def __init__(self, dashboard_title: str = "Autonomous Intelligence Dashboard"):
        """Initialize dashboard generator."""
        self.title = dashboard_title
        self.panels: List[GrafanaPanel] = []
        self.uid = "autonomous-intelligence-v1"
        self.data_source = "Prometheus"

    def add_decision_timeline_panel(self) -> GrafanaPanel:
        """Panel 1: Real-time decision timeline."""
        panel = {
            "title": "Autonomous Decisions Timeline",
            "type": "timeseries",
            "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0},
            "targets": [
                {
                    "expr": "rate(autonomous_decisions_total[5m])",
                    "legendFormat": "{{decision_type}}",
                    "refId": "A",
                },
                {
                    "expr": "rate(autonomous_decisions_auto_executed_total[5m])",
                    "legendFormat": "Auto-Executed",
                    "refId": "B",
                },
                {
                    "expr": "rate(autonomous_decisions_escalated_total[5m])",
                    "legendFormat": "Escalated",
                    "refId": "C",
                },
            ],
            "options": {
                "tooltip": {"mode": "multi"},
                "legend": {"calcs": ["mean", "max"], "placement": "bottom"},
                "thresholds": {
                    "mode": "absolute",
                    "steps": [
                        {"color": "green", "value": None},
                        {"color": "red", "value": 80},
                    ],
                },
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "palette-classic"},
                    "custom": {"lineWidth": 2},
                    "unit": "short",
                },
            },
        }
        self.panels.append(panel)
        return panel

    def add_confidence_distribution_panel(self) -> GrafanaPanel:
        """Panel 2: Confidence level distribution."""
        panel = {
            "title": "Decision Confidence Distribution",
            "type": "piechart",
            "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0},
            "targets": [
                {
                    "expr": "sum by (confidence_level) (autonomous_decisions_confidence)",
                    "refId": "A",
                }
            ],
            "options": {
                "reduceOptions": {
                    "values": False,
                    "fields": "",
                    "calcs": ["lastNotNull"],
                },
                "pieType": "donut",
                "displayLabels": ["name", "percent"],
                "legend": {"placement": "right", "values": []},
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "palette-classic"},
                    "mappings": [],
                    "unit": "short",
                },
                "overrides": [
                    {
                        "matcher": {"id": "byName", "options": "high"},
                        "properties": [
                            {"id": "color", "value": {"mode": "fixed", "fixedColor": "green"}},
                        ],
                    },
                    {
                        "matcher": {"id": "byName", "options": "medium"},
                        "properties": [
                            {"id": "color", "value": {"mode": "fixed", "fixedColor": "yellow"}},
                        ],
                    },
                    {
                        "matcher": {"id": "byName", "options": "low"},
                        "properties": [
                            {"id": "color", "value": {"mode": "fixed", "fixedColor": "red"}},
                        ],
                    },
                ],
            },
        }
        self.panels.append(panel)
        return panel

    def add_slo_breach_prevention_panel(self) -> GrafanaPanel:
        """Panel 3: SLO breach prevention rate."""
        panel = {
            "title": "SLO Breaches Prevented (24h)",
            "type": "stat",
            "gridPos": {"h": 4, "w": 6, "x": 0, "y": 8},
            "targets": [
                {
                    "expr": "sum(increase(slo_breaches_prevented_total[24h]))",
                    "refId": "A",
                }
            ],
            "options": {
                "colorMode": "background",
                "graphMode": "area",
                "orientation": "auto",
                "reduceOptions": {
                    "values": False,
                    "fields": "",
                    "calcs": ["lastNotNull"],
                },
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "thresholds"},
                    "mappings": [],
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "red", "value": None},
                            {"color": "yellow", "value": 5},
                            {"color": "green", "value": 10},
                        ],
                    },
                    "unit": "short",
                },
            },
        }
        self.panels.append(panel)
        return panel

    def add_execution_success_rate_panel(self) -> GrafanaPanel:
        """Panel 4: Remediation execution success rate."""
        panel = {
            "title": "Execution Success Rate (24h)",
            "type": "gauge",
            "gridPos": {"h": 4, "w": 6, "x": 6, "y": 8},
            "targets": [
                {
                    "expr": "sum(increase(remediation_executions_successful_total[24h])) / sum(increase(remediation_executions_total[24h]))",
                    "refId": "A",
                }
            ],
            "options": {
                "orientation": "auto",
                "textMode": "auto",
                "reduceOptions": {
                    "values": False,
                    "fields": "",
                    "calcs": ["lastNotNull"],
                },
                "showThresholdLabels": False,
                "showThresholdMarkers": True,
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "thresholds"},
                    "mappings": [],
                    "max": 1,
                    "min": 0,
                    "thresholds": {
                        "mode": "percentage",
                        "steps": [
                            {"color": "red", "value": None},
                            {"color": "yellow", "value": 80},
                            {"color": "green", "value": 95},
                        ],
                    },
                    "unit": "percentunit",
                },
            },
        }
        self.panels.append(panel)
        return panel

    def add_prediction_accuracy_panel(self) -> GrafanaPanel:
        """Panel 5: Model prediction accuracy."""
        panel = {
            "title": "Prediction Accuracy Rate",
            "type": "gauge",
            "gridPos": {"h": 4, "w": 6, "x": 12, "y": 8},
            "targets": [
                {
                    "expr": "sum(increase(predictions_accurate_total[7d])) / sum(increase(predictions_total[7d]))",
                    "refId": "A",
                }
            ],
            "options": {
                "orientation": "auto",
                "textMode": "auto",
                "reduceOptions": {
                    "values": False,
                    "fields": "",
                    "calcs": ["lastNotNull"],
                },
                "showThresholdLabels": False,
                "showThresholdMarkers": True,
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "thresholds"},
                    "mappings": [],
                    "max": 1,
                    "min": 0,
                    "thresholds": {
                        "mode": "percentage",
                        "steps": [
                            {"color": "red", "value": None},
                            {"color": "yellow", "value": 70},
                            {"color": "green", "value": 85},
                        ],
                    },
                    "unit": "percentunit",
                },
            },
        }
        self.panels.append(panel)
        return panel

    def add_auto_execution_rate_panel(self) -> GrafanaPanel:
        """Panel 6: Auto-execution rate vs escalation."""
        panel = {
            "title": "Auto-Execution Rate",
            "type": "stat",
            "gridPos": {"h": 4, "w": 6, "x": 18, "y": 8},
            "targets": [
                {
                    "expr": "sum(increase(autonomous_decisions_auto_executed_total[24h])) / sum(increase(autonomous_decisions_total[24h]))",
                    "refId": "A",
                }
            ],
            "options": {
                "colorMode": "background",
                "graphMode": "area",
                "orientation": "auto",
                "reduceOptions": {
                    "values": False,
                    "fields": "",
                    "calcs": ["lastNotNull"],
                },
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "thresholds"},
                    "mappings": [],
                    "thresholds": {
                        "mode": "percentage",
                        "steps": [
                            {"color": "red", "value": None},
                            {"color": "yellow", "value": 50},
                            {"color": "green", "value": 75},
                        ],
                    },
                    "unit": "percentunit",
                },
            },
        }
        self.panels.append(panel)
        return panel

    def add_decision_impact_panel(self) -> GrafanaPanel:
        """Panel 7: Decision impact on SLO compliance."""
        panel = {
            "title": "SLO Compliance Before/After Decision",
            "type": "timeseries",
            "gridPos": {"h": 8, "w": 12, "x": 0, "y": 12},
            "targets": [
                {
                    "expr": "avg(slo_compliance_before_decision)",
                    "legendFormat": "Before",
                    "refId": "A",
                },
                {
                    "expr": "avg(slo_compliance_after_decision)",
                    "legendFormat": "After",
                    "refId": "B",
                },
            ],
            "options": {
                "tooltip": {"mode": "multi"},
                "legend": {"calcs": ["mean", "max"], "placement": "bottom"},
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "palette-classic"},
                    "custom": {"lineWidth": 2},
                    "unit": "percentunit",
                },
            },
        }
        self.panels.append(panel)
        return panel

    def add_remediation_duration_panel(self) -> GrafanaPanel:
        """Panel 8: Remediation duration analysis."""
        panel = {
            "title": "Avg Remediation Duration by Strategy",
            "type": "barchart",
            "gridPos": {"h": 8, "w": 12, "x": 12, "y": 12},
            "targets": [
                {
                    "expr": "avg by (strategy) (remediation_duration_seconds)",
                    "refId": "A",
                }
            ],
            "options": {
                "orientation": "auto",
                "displayMode": "auto",
                "reduceOptions": {
                    "values": False,
                    "fields": "",
                    "calcs": ["lastNotNull"],
                },
                "legend": {"placement": "bottom", "values": []},
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "palette-classic"},
                    "unit": "seconds",
                },
            },
        }
        self.panels.append(panel)
        return panel

    def add_alert_table_panel(self) -> GrafanaPanel:
        """Panel 9: Recent alerts and decisions (table)."""
        panel = {
            "title": "Recent Autonomous Decisions (Last 24h)",
            "type": "table",
            "gridPos": {"h": 8, "w": 24, "x": 0, "y": 20},
            "targets": [
                {
                    "expr": "topk(20, sort_desc(autonomous_decisions{timestamp>'24h'}))",
                    "format": "table",
                    "refId": "A",
                }
            ],
            "options": {
                "showHeader": True,
                "sortBy": [{"displayName": "timestamp", "desc": True}],
                "footer": {
                    "countRows": False,
                    "fields": "",
                    "values": False,
                },
            },
            "fieldConfig": {
                "defaults": {
                    "color": {"mode": "thresholds"},
                    "custom": {
                        "filterable": True,
                        "align": "auto",
                        "displayMode": "auto",
                    },
                    "mappings": [],
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "green", "value": None},
                        ],
                    },
                },
                "overrides": [
                    {
                        "matcher": {"id": "byName", "options": "confidence"},
                        "properties": [
                            {
                                "id": "custom.displayMode",
                                "value": "color-background",
                            },
                            {
                                "id": "color",
                                "value": {
                                    "mode": "thresholds",
                                    "steps": [
                                        {
                                            "color": "red",
                                            "value": None,
                                        },
                                        {
                                            "color": "yellow",
                                            "value": 0.6,
                                        },
                                        {
                                            "color": "green",
                                            "value": 0.85,
                                        },
                                    ],
                                },
                            },
                        ],
                    },
                ],
            },
        }
        self.panels.append(panel)
        return panel

    def generate_dashboard(self) -> Dict[str, Any]:
        """Generate complete Grafana dashboard JSON."""
        # Add all panels
        self.add_decision_timeline_panel()
        self.add_confidence_distribution_panel()
        self.add_slo_breach_prevention_panel()
        self.add_execution_success_rate_panel()
        self.add_prediction_accuracy_panel()
        self.add_auto_execution_rate_panel()
        self.add_decision_impact_panel()
        self.add_remediation_duration_panel()
        self.add_alert_table_panel()

        dashboard = {
            "id": None,
            "uid": self.uid,
            "title": self.title,
            "tags": ["autonomous", "intelligence", "reliability"],
            "timezone": "browser",
            "schemaVersion": 36,
            "version": 1,
            "refresh": "30s",
            "time": {
                "from": "now-24h",
                "to": "now",
            },
            "timepicker": {
                "refresh_intervals": ["10s", "30s", "1m", "5m", "15m", "30m", "1h"],
            },
            "templating": {
                "list": [
                    {
                        "name": "datasource",
                        "type": "datasource",
                        "datasource": "prometheus",
                        "current": {"text": "Prometheus", "value": "prometheus"},
                    },
                    {
                        "name": "service",
                        "type": "query",
                        "datasource": "prometheus",
                        "query": "label_values(up, service)",
                        "current": {"text": "All", "value": "$__all"},
                        "multi": True,
                    },
                ]
            },
            "panels": self.panels,
            "annotations": {
                "list": [
                    {
                        "builtIn": 1,
                        "datasource": "Grafana",
                        "enable": True,
                        "hide": True,
                        "iconColor": "rgba(0, 211, 255, 1)",
                        "name": "Annotations & Alerts",
                        "type": "dashboard",
                    }
                ]
            },
        }

        return dashboard


def create_intelligence_dashboard_json(
    output_file: str = "intelligence_dashboard.json",
) -> str:
    """Create and save intelligence dashboard JSON."""
    generator = IntelligenceDashboardGenerator()
    dashboard = generator.generate_dashboard()

    with open(output_file, "w") as f:
        json.dump(dashboard, f, indent=2)

    print(f"✅ Dashboard JSON created: {output_file}")
    return output_file


# Example usage and deployment instructions
if __name__ == "__main__":
    # Generate dashboard
    output_file = create_intelligence_dashboard_json(
        output_file="intelligence_dashboard.json"
    )

    print("\n📊 Autonomous Intelligence Dashboard")
    print("=" * 50)
    print("\nDashboard Components:")
    print("  1️⃣  Decision Timeline - Real-time decision rate")
    print("  2️⃣  Confidence Distribution - Pie chart of confidence levels")
    print("  3️⃣  Breaches Prevented - Count of prevented SLO breaches (24h)")
    print("  4️⃣  Success Rate - Remediation execution success percentage")
    print("  5️⃣  Accuracy Rate - Prediction accuracy (7 days)")
    print("  6️⃣  Auto-Execution Rate - % auto-executed vs escalated")
    print("  7️⃣  Compliance Impact - SLO compliance before/after decision")
    print("  8️⃣  Duration Analysis - Avg time per remediation strategy")
    print("  9️⃣  Recent Decisions - Table of last 20 autonomous decisions")

    print(f"\n🚀 Import to Grafana:")
    print(f"   1. Open Grafana Dashboard UI")
    print(f"   2. Click '+' → Import")
    print(f"   3. Upload '{output_file}'")
    print(f"   4. Select Prometheus datasource")
    print(f"   5. Click 'Import'")
