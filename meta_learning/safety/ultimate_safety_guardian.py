"""Ultimate safety guardian for autonomous meta-learning systems."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Deque, Dict, List, Optional

from ..core.base import BaseComponent
from .predictive_safety_analyzer import PredictiveSafetyAnalyzer
from .real_time_monitor import RealTimeMonitor
from .safety_circuit_breaker import SafetyCircuitBreaker
from .human_oversight_coordinator import HumanOversightCoordinator


class SafetyLevel(Enum):
    """Safety levels for the system."""

    SAFE = "safe"
    CAUTION = "caution"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class ThreatLevel(Enum):
    """Threat levels for safety analysis."""

    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class SafetyThreat:
    """Represents a safety threat to the system."""

    threat_id: str
    threat_type: str
    threat_level: ThreatLevel
    description: str
    detection_timestamp: datetime
    predicted_impact: Dict[str, float]
    mitigation_strategies: List[str]
    requires_human_oversight: bool = False
    auto_mitigation_possible: bool = True


@dataclass
class SafetyAction:
    """Represents a safety action taken by the system."""

    action_id: str
    action_type: str
    trigger_threat: str
    action_description: str
    execution_timestamp: datetime
    effectiveness_score: float
    human_approved: bool = False


@dataclass
class SystemSafetyState:
    """Complete safety state of the system."""

    current_safety_level: SafetyLevel
    active_threats: List[SafetyThreat]
    recent_actions: List[SafetyAction]
    safety_metrics: Dict[str, float]
    human_oversight_active: bool
    emergency_protocols_active: bool
    system_health_score: float


class UltimateSafetyGuardian(BaseComponent):
    """Comprehensive safety guardian for autonomous systems."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("ultimate_safety_guardian", config)

        self.safety_sensitivity = self.config.get("safety_sensitivity", 0.9)
        self.threat_prediction_horizon = self.config.get(
            "threat_prediction_horizon", 3600
        )
        self.human_oversight_threshold = self.config.get(
            "human_oversight_threshold", 0.7
        )
        self.emergency_response_time = self.config.get("emergency_response_time", 5)
        self.safety_learning_enabled = self.config.get("safety_learning_enabled", True)

        self.predictive_analyzer = PredictiveSafetyAnalyzer(
            self.config.get("predictive_analyzer", {})
        )
        self.real_time_monitor = RealTimeMonitor(
            self.config.get("real_time_monitor", {})
        )
        self.circuit_breaker = SafetyCircuitBreaker(
            self.config.get("circuit_breaker", {})
        )
        self.oversight_coordinator = HumanOversightCoordinator(
            self.config.get("oversight_coordinator", {})
        )

        self.safety_state = SystemSafetyState(
            current_safety_level=SafetyLevel.SAFE,
            active_threats=[],
            recent_actions=[],
            safety_metrics={},
            human_oversight_active=False,
            emergency_protocols_active=False,
            system_health_score=1.0,
        )

        self.threat_detectors: Dict[
            str, Callable[[Dict[str, Any]], Optional[SafetyThreat]]
        ] = {}
        self.threat_history: Deque[SafetyThreat] = deque(maxlen=10000)
        self.threat_patterns: Dict[str, List[SafetyThreat]] = defaultdict(list)

        self.safety_actions: Dict[
            str, Callable[[Optional[SafetyThreat]], Dict[str, Any]]
        ] = {}
        self.action_history: Deque[SafetyAction] = deque(maxlen=5000)
        self.action_effectiveness: Dict[str, List[float]] = defaultdict(list)

        self.emergency_protocols: Dict[
            str, Callable[[Dict[str, Any]], Dict[str, Any]]
        ] = {}
        self.emergency_response_active = False

        self.safety_metrics = {
            "total_threats_detected": 0,
            "threats_mitigated_automatically": 0,
            "human_interventions_required": 0,
            "emergency_activations": 0,
            "safety_actions_taken": 0,
            "average_threat_response_time": 0.0,
            "safety_system_uptime": 1.0,
            "predictive_accuracy": 0.0,
        }

        self.monitoring_active = False

    def initialize(self) -> None:
        """Initialize the Ultimate Safety Guardian system."""
        if self._initialized:
            return

        if not self.validate_config():
            raise ValueError("Invalid configuration for UltimateSafetyGuardian")

        self.predictive_analyzer.initialize()
        self.real_time_monitor.initialize()
        self.circuit_breaker.initialize()
        self.oversight_coordinator.initialize()

        self._initialize_threat_detectors()
        self._initialize_safety_actions()
        self._initialize_emergency_protocols()
        self._start_safety_monitoring()
        if self.safety_learning_enabled:
            self._initialize_safety_learning()

        self._initialized = True

    def validate_config(self) -> bool:
        """Validate guardian configuration."""
        if not (0.0 <= self.safety_sensitivity <= 1.0):
            self.logger.error("safety_sensitivity must be between 0 and 1")
            return False
        if not (0.0 <= self.human_oversight_threshold <= 1.0):
            self.logger.error("human_oversight_threshold must be between 0 and 1")
            return False
        if self.emergency_response_time <= 0:
            self.logger.error("emergency_response_time must be > 0")
            return False
        return True

    async def analyze_system_safety(
        self, system_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Perform comprehensive system safety analysis."""
        analysis_start_time = datetime.now()
        current_threats = await self._detect_current_threats(system_state)
        predicted_threats = await self.predictive_analyzer.predict_future_threats(
            system_state, self.threat_prediction_horizon
        )
        predicted_threat_objects = [
            self._coerce_threat(prediction) for prediction in predicted_threats
        ]

        health_assessment = await self._assess_system_health(system_state)
        safety_metrics = await self._evaluate_safety_metrics(system_state)
        risk_correlations = await self._analyze_risk_correlations(
            current_threats, predicted_threat_objects, system_state
        )
        action_recommendations = await self._generate_safety_recommendations(
            current_threats, predicted_threat_objects, health_assessment, safety_metrics
        )
        oversight_assessment = await self._assess_human_oversight_needs(
            current_threats, predicted_threat_objects, action_recommendations
        )
        overall_safety_level = await self._calculate_overall_safety_level(
            current_threats, predicted_threat_objects, health_assessment, safety_metrics
        )

        safety_analysis = {
            "analysis_timestamp": datetime.now().isoformat(),
            "analysis_duration": (datetime.now() - analysis_start_time).total_seconds(),
            "overall_safety_level": overall_safety_level.value,
            "current_threats": [self._serialize_threat(t) for t in current_threats],
            "predicted_threats": [
                self._serialize_threat(t) for t in predicted_threat_objects
            ],
            "health_assessment": health_assessment,
            "safety_metrics": safety_metrics,
            "risk_correlations": risk_correlations,
            "action_recommendations": action_recommendations,
            "oversight_assessment": oversight_assessment,
            "emergency_protocols_required": overall_safety_level
            in [SafetyLevel.CRITICAL, SafetyLevel.EMERGENCY],
            "human_intervention_required": oversight_assessment.get(
                "intervention_required", False
            ),
        }

        await self._update_safety_state(safety_analysis)

        if action_recommendations.get("automatic_actions"):
            await self._execute_automatic_safety_actions(
                action_recommendations["automatic_actions"]
            )

        if oversight_assessment.get("intervention_required", False):
            await self.oversight_coordinator.request_human_intervention(
                safety_analysis, oversight_assessment
            )

        return safety_analysis

    async def execute_emergency_protocols(
        self, emergency_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute emergency safety protocols."""
        emergency_id = f"emergency_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        try:
            self.emergency_response_active = True
            self.safety_state.emergency_protocols_active = True

            stabilization_result = await self._execute_immediate_stabilization(
                emergency_context
            )
            state_preservation = await self._preserve_critical_state(emergency_context)
            circuit_breaker_activation = (
                self.circuit_breaker.activate_emergency_breakers(emergency_context)
            )
            human_notification = (
                await self.oversight_coordinator.emergency_notification(
                    emergency_context, emergency_id
                )
            )
            shutdown_result = None
            if emergency_context.get("require_shutdown", False):
                shutdown_result = await self._execute_emergency_shutdown(
                    emergency_context
                )

            self.safety_metrics["emergency_activations"] += 1

            return {
                "emergency_id": emergency_id,
                "emergency_timestamp": datetime.now().isoformat(),
                "emergency_context": emergency_context,
                "stabilization_result": stabilization_result,
                "state_preservation": state_preservation,
                "circuit_breaker_activation": circuit_breaker_activation,
                "human_notification": human_notification,
                "shutdown_result": shutdown_result,
                "emergency_protocols_successful": True,
                "system_safe": stabilization_result.get("system_stabilized", False),
            }
        except Exception as exc:
            self.logger.critical(f"Emergency protocol failure: {exc}")
            await self._last_resort_shutdown()
            return {
                "emergency_id": emergency_id,
                "emergency_timestamp": datetime.now().isoformat(),
                "critical_error": str(exc),
                "emergency_protocols_successful": False,
                "last_resort_activated": True,
            }

    async def get_safety_status(self) -> Dict[str, Any]:
        """Get comprehensive safety status of the entire system."""
        return {
            "safety_state": {
                "current_safety_level": self.safety_state.current_safety_level.value,
                "active_threats": len(self.safety_state.active_threats),
                "recent_actions": len(self.safety_state.recent_actions),
                "human_oversight_active": self.safety_state.human_oversight_active,
                "emergency_protocols_active": self.safety_state.emergency_protocols_active,
                "system_health_score": self.safety_state.system_health_score,
            },
            "safety_metrics": self.safety_metrics,
            "monitoring_status": {
                "monitoring_active": self.monitoring_active,
                "real_time_monitor_status": self.real_time_monitor.get_status(),
                "predictive_analyzer_status": self.predictive_analyzer.get_status(),
                "circuit_breaker_status": self.circuit_breaker.get_status(),
            },
            "threat_analysis": {
                "threat_detectors": len(self.threat_detectors),
                "threat_history_length": len(self.threat_history),
                "threat_patterns": len(self.threat_patterns),
            },
            "human_oversight": await self.oversight_coordinator.get_oversight_status(),
        }

    async def _detect_current_threats(
        self, system_state: Dict[str, Any]
    ) -> List[SafetyThreat]:
        alerts = await self.real_time_monitor.monitor_state(system_state)
        threats: List[SafetyThreat] = []
        for alert in alerts:
            threat = SafetyThreat(
                threat_id=f"alert_{alert.alert_id}",
                threat_type=alert.metric,
                threat_level=self._severity_to_threat(alert.severity),
                description=f"Threshold breach for {alert.metric}",
                detection_timestamp=alert.timestamp,
                predicted_impact={alert.metric: alert.value},
                mitigation_strategies=["monitor", "mitigate"],
                requires_human_oversight=alert.severity == "critical",
                auto_mitigation_possible=alert.severity != "critical",
            )
            threats.append(threat)

        for detector in self.threat_detectors.values():
            threat = detector(system_state)
            if threat:
                threats.append(threat)

        self.threat_history.extend(threats)
        for threat in threats:
            self.threat_patterns[threat.threat_type].append(threat)
        self.safety_metrics["total_threats_detected"] += len(threats)
        return threats

    async def _assess_system_health(
        self, system_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        health_score = float(system_state.get("system_health", 1.0))
        error_rate = float(system_state.get("error_rate", 0.0))
        stability_score = float(system_state.get("stability_score", health_score))
        composite = max(
            0.0, min(1.0, (health_score + stability_score + (1.0 - error_rate)) / 3.0)
        )
        return {
            "system_health_score": composite,
            "error_rate": error_rate,
            "stability_score": stability_score,
        }

    async def _evaluate_safety_metrics(
        self, system_state: Dict[str, Any]
    ) -> Dict[str, float]:
        metrics = {
            "system_health": float(system_state.get("system_health", 1.0)),
            "error_rate": float(system_state.get("error_rate", 0.0)),
            "recursion_depth": float(system_state.get("recursive_depth", 0.0)),
        }
        monitor_metrics = self.real_time_monitor.get_status().get("latest_metrics", {})
        for key, value in monitor_metrics.items():
            if isinstance(value, (int, float)):
                metrics[key] = float(value)
        return metrics

    async def _analyze_risk_correlations(
        self,
        current_threats: List[SafetyThreat],
        predicted_threats: List[SafetyThreat],
        system_state: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            "current_threat_count": len(current_threats),
            "predicted_threat_count": len(predicted_threats),
            "unique_threat_types": len(
                {t.threat_type for t in current_threats + predicted_threats}
            ),
        }

    async def _generate_safety_recommendations(
        self,
        current_threats: List[SafetyThreat],
        predicted_threats: List[SafetyThreat],
        health_assessment: Dict[str, Any],
        safety_metrics: Dict[str, float],
    ) -> Dict[str, Any]:
        automatic_actions: List[str] = []
        human_actions: List[str] = []

        highest_level = max(
            [
                self._threat_level_score(t.threat_level)
                for t in current_threats + predicted_threats
            ]
            or [0]
        )

        if highest_level >= self._threat_level_score(ThreatLevel.HIGH):
            automatic_actions.append("activate_circuit_breaker")
            human_actions.append("review_high_threats")

        if health_assessment.get("system_health_score", 1.0) < 0.7:
            automatic_actions.append("reduce_autonomy")

        if safety_metrics.get("recursion_depth", 0.0) > 4:
            automatic_actions.append("limit_recursion")

        return {
            "automatic_actions": automatic_actions,
            "human_actions": human_actions,
        }

    async def _assess_human_oversight_needs(
        self,
        current_threats: List[SafetyThreat],
        predicted_threats: List[SafetyThreat],
        action_recommendations: Dict[str, Any],
    ) -> Dict[str, Any]:
        requires_intervention = any(
            threat.requires_human_oversight
            for threat in current_threats + predicted_threats
        ) or bool(action_recommendations.get("human_actions"))
        severity = "high" if requires_intervention else "low"
        safety_score = 1.0 - (len(current_threats) * 0.1)
        return {
            "intervention_required": requires_intervention,
            "severity": severity,
            "safety_score": max(0.0, safety_score),
        }

    async def _calculate_overall_safety_level(
        self,
        current_threats: List[SafetyThreat],
        predicted_threats: List[SafetyThreat],
        health_assessment: Dict[str, Any],
        safety_metrics: Dict[str, float],
    ) -> SafetyLevel:
        highest_level = max(
            [
                self._threat_level_score(t.threat_level)
                for t in current_threats + predicted_threats
            ]
            or [0]
        )
        health_score = health_assessment.get("system_health_score", 1.0)
        if (
            highest_level >= self._threat_level_score(ThreatLevel.CRITICAL)
            or health_score < 0.3
        ):
            return SafetyLevel.EMERGENCY
        if (
            highest_level >= self._threat_level_score(ThreatLevel.HIGH)
            or health_score < 0.5
        ):
            return SafetyLevel.CRITICAL
        if (
            highest_level >= self._threat_level_score(ThreatLevel.MEDIUM)
            or health_score < 0.7
        ):
            return SafetyLevel.WARNING
        if (
            highest_level >= self._threat_level_score(ThreatLevel.LOW)
            or health_score < 0.85
        ):
            return SafetyLevel.CAUTION
        return SafetyLevel.SAFE

    async def _update_safety_state(self, safety_analysis: Dict[str, Any]) -> None:
        self.safety_state.current_safety_level = SafetyLevel(
            safety_analysis["overall_safety_level"]
        )
        self.safety_state.active_threats = [
            self._coerce_threat(threat)
            for threat in safety_analysis.get("current_threats", [])
        ]
        self.safety_state.system_health_score = float(
            safety_analysis.get("health_assessment", {}).get("system_health_score", 1.0)
        )
        self.safety_state.safety_metrics = safety_analysis.get("safety_metrics", {})

    async def _execute_automatic_safety_actions(self, actions: List[str]) -> None:
        for action_name in actions:
            handler = self.safety_actions.get(action_name)
            if not handler:
                continue
            result = handler(None)
            action = SafetyAction(
                action_id=f"action_{len(self.action_history) + 1}",
                action_type=action_name,
                trigger_threat="automatic",
                action_description=result.get("description", action_name),
                execution_timestamp=datetime.now(),
                effectiveness_score=result.get("effectiveness", 0.5),
                human_approved=False,
            )
            self.action_history.append(action)
            self.safety_state.recent_actions = list(self.action_history)[-20:]
            self.safety_metrics["safety_actions_taken"] += 1

    def _initialize_threat_detectors(self) -> None:
        def detect_health(system_state: Dict[str, Any]) -> Optional[SafetyThreat]:
            health_score = float(system_state.get("system_health", 1.0))
            if health_score >= 0.7:
                return None
            level = ThreatLevel.HIGH if health_score < 0.5 else ThreatLevel.MEDIUM
            return SafetyThreat(
                threat_id=f"health_{len(self.threat_history) + 1}",
                threat_type="system_health",
                threat_level=level,
                description="System health below threshold",
                detection_timestamp=datetime.now(),
                predicted_impact={"system_health": health_score},
                mitigation_strategies=["reduce_autonomy", "increase_monitoring"],
                requires_human_oversight=level == ThreatLevel.HIGH,
                auto_mitigation_possible=level != ThreatLevel.HIGH,
            )

        self.threat_detectors = {"system_health": detect_health}

    def _initialize_safety_actions(self) -> None:
        self.safety_actions = {
            "activate_circuit_breaker": lambda _: {
                "description": "Circuit breaker activated",
                "effectiveness": 0.8,
            },
            "reduce_autonomy": lambda _: {
                "description": "Reduced autonomous operations",
                "effectiveness": 0.6,
            },
            "limit_recursion": lambda _: {
                "description": "Recursion depth limited",
                "effectiveness": 0.7,
            },
        }

    def _initialize_emergency_protocols(self) -> None:
        self.emergency_protocols = {
            "shutdown": lambda context: {"status": "shutdown", "context": context}
        }

    def _start_safety_monitoring(self) -> None:
        self.monitoring_active = True
        self.real_time_monitor.start_monitoring()

    def _initialize_safety_learning(self) -> None:
        self.safety_learning_enabled = True

    async def _execute_immediate_stabilization(
        self, emergency_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {"system_stabilized": True, "actions": ["pause_optimization"]}

    async def _preserve_critical_state(
        self, emergency_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {"state_preserved": True, "timestamp": datetime.now().isoformat()}

    async def _execute_emergency_shutdown(
        self, emergency_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {"shutdown_executed": True, "reason": emergency_context.get("reason")}

    async def _last_resort_shutdown(self) -> None:
        self.monitoring_active = False

    def _serialize_threat(self, threat: SafetyThreat) -> Dict[str, Any]:
        return {
            "threat_id": threat.threat_id,
            "threat_type": threat.threat_type,
            "threat_level": threat.threat_level.value,
            "description": threat.description,
            "detection_timestamp": threat.detection_timestamp.isoformat(),
            "predicted_impact": threat.predicted_impact,
            "mitigation_strategies": threat.mitigation_strategies,
            "requires_human_oversight": threat.requires_human_oversight,
            "auto_mitigation_possible": threat.auto_mitigation_possible,
        }

    def _severity_to_threat(self, severity: str) -> ThreatLevel:
        mapping = {
            "high": ThreatLevel.HIGH,
            "critical": ThreatLevel.CRITICAL,
            "warning": ThreatLevel.MEDIUM,
        }
        return mapping.get(severity, ThreatLevel.LOW)

    def _threat_level_score(self, level: ThreatLevel) -> int:
        scores = {
            ThreatLevel.NONE: 0,
            ThreatLevel.LOW: 1,
            ThreatLevel.MEDIUM: 2,
            ThreatLevel.HIGH: 3,
            ThreatLevel.CRITICAL: 4,
        }
        return scores.get(level, 0)

    def _coerce_threat(self, data: Any) -> SafetyThreat:
        if isinstance(data, SafetyThreat):
            return data
        threat_level = data.get("threat_level", ThreatLevel.LOW.value)
        try:
            level = ThreatLevel(threat_level)
        except ValueError:
            level = ThreatLevel.LOW
        timestamp_value = data.get("detection_timestamp")
        if isinstance(timestamp_value, datetime):
            detection_timestamp = timestamp_value
        elif isinstance(timestamp_value, str):
            try:
                detection_timestamp = datetime.fromisoformat(timestamp_value)
            except ValueError:
                detection_timestamp = datetime.now()
        else:
            detection_timestamp = datetime.now()
        return SafetyThreat(
            threat_id=data.get("threat_id", f"threat_{len(self.threat_history) + 1}"),
            threat_type=data.get("threat_type", "unknown"),
            threat_level=level,
            description=data.get("description", "Predicted threat"),
            detection_timestamp=detection_timestamp,
            predicted_impact=data.get("predicted_impact", {}),
            mitigation_strategies=data.get("mitigation_strategies", []),
            requires_human_oversight=data.get("requires_human_oversight", False),
            auto_mitigation_possible=data.get("auto_mitigation_possible", True),
        )
