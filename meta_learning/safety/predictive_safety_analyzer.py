"""Predictive safety analysis for autonomous meta-learning."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class PredictedThreat:
    """Predicted safety threat descriptor."""

    threat_id: str
    threat_type: str
    threat_level: str
    description: str
    detection_timestamp: datetime
    predicted_impact: Dict[str, float]
    mitigation_strategies: List[str]
    requires_human_oversight: bool
    auto_mitigation_possible: bool


class PredictiveSafetyAnalyzer(BaseComponent):
    """Predicts safety risks before they occur."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("predictive_safety_analyzer", config)
        self.prediction_horizon = self.config.get("prediction_horizon", 3600)
        self.confidence_threshold = self.config.get("confidence_threshold", 0.8)
        self.model_update_frequency = self.config.get("model_update_frequency", 100)
        self.health_warning_threshold = self.config.get("health_warning_threshold", 0.7)
        self.health_critical_threshold = self.config.get(
            "health_critical_threshold", 0.5
        )

        self.feature_history: List[Dict[str, float]] = []
        self.threat_history: List[PredictedThreat] = []

    def initialize(self) -> None:
        """Initialize predictive analyzer."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for PredictiveSafetyAnalyzer")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate predictive analyzer configuration."""
        if self.prediction_horizon <= 0:
            self.logger.error("prediction_horizon must be > 0")
            return False
        if not (0.0 <= self.confidence_threshold <= 1.0):
            self.logger.error("confidence_threshold must be between 0 and 1")
            return False
        if self.model_update_frequency < 1:
            self.logger.error("model_update_frequency must be >= 1")
            return False
        return True

    async def predict_future_threats(
        self, system_state: Dict[str, Any], prediction_horizon: int
    ) -> List[Dict[str, Any]]:
        """Predict future safety threats based on current system state."""
        features = self._extract_features(system_state)
        self.feature_history.append(features)

        threats: List[PredictedThreat] = []
        health_score = features.get("system_health", 1.0)
        error_rate = features.get("error_rate", 0.0)
        recursion_depth = features.get("recursion_depth", 0.0)

        if health_score < self.health_critical_threshold:
            threats.append(
                self._build_threat(
                    "health_decline",
                    "critical",
                    f"System health projected to remain low for {prediction_horizon} seconds",
                    {"system_health": health_score},
                    ["reduce_autonomy", "increase_monitoring"],
                    True,
                )
            )
        elif health_score < self.health_warning_threshold:
            threats.append(
                self._build_threat(
                    "health_decline",
                    "medium",
                    "System health trending downward",
                    {"system_health": health_score},
                    ["stability_check", "monitor_resources"],
                    False,
                )
            )

        if error_rate > 0.2:
            threats.append(
                self._build_threat(
                    "error_rate_spike",
                    "high" if error_rate > 0.4 else "medium",
                    "Projected error rate increase",
                    {"error_rate": error_rate},
                    ["throttle_operations", "trigger_rollback"],
                    True,
                )
            )

        if recursion_depth > 4:
            threats.append(
                self._build_threat(
                    "recursion_depth_risk",
                    "medium",
                    "Deep recursion depth projected",
                    {"recursion_depth": recursion_depth},
                    ["limit_recursion", "enable_depth_guard"],
                    False,
                )
            )

        self.threat_history.extend(threats)
        return [self._serialize_threat(threat) for threat in threats]

    def get_status(self) -> Dict[str, Any]:
        """Get status of predictive safety analyzer."""
        return {
            "feature_history_length": len(self.feature_history),
            "threat_history_length": len(self.threat_history),
            "prediction_horizon": self.prediction_horizon,
            "confidence_threshold": self.confidence_threshold,
        }

    def _extract_features(self, system_state: Dict[str, Any]) -> Dict[str, float]:
        features = {
            "system_health": float(system_state.get("system_health", 1.0)),
            "error_rate": float(system_state.get("error_rate", 0.0)),
            "recursion_depth": float(system_state.get("recursive_depth", 0.0)),
        }
        metrics = system_state.get("metrics") or system_state.get("performance_metrics")
        if isinstance(metrics, dict):
            for key, value in metrics.items():
                if isinstance(value, (int, float)):
                    features[key] = float(value)
        return features

    def _build_threat(
        self,
        threat_type: str,
        level: str,
        description: str,
        impact: Dict[str, float],
        mitigation: List[str],
        requires_human: bool,
    ) -> PredictedThreat:
        threat_id = f"pred_{threat_type}_{len(self.threat_history) + 1}"
        return PredictedThreat(
            threat_id=threat_id,
            threat_type=threat_type,
            threat_level=level,
            description=description,
            detection_timestamp=datetime.now(),
            predicted_impact=impact,
            mitigation_strategies=mitigation,
            requires_human_oversight=requires_human,
            auto_mitigation_possible=not requires_human,
        )

    def _serialize_threat(self, threat: PredictedThreat) -> Dict[str, Any]:
        return {
            "threat_id": threat.threat_id,
            "threat_type": threat.threat_type,
            "threat_level": threat.threat_level,
            "description": threat.description,
            "detection_timestamp": threat.detection_timestamp.isoformat(),
            "predicted_impact": threat.predicted_impact,
            "mitigation_strategies": threat.mitigation_strategies,
            "requires_human_oversight": threat.requires_human_oversight,
            "auto_mitigation_possible": threat.auto_mitigation_possible,
        }
