"""Registry for Phase 2 baseline components."""

from __future__ import annotations

from typing import Any, Dict

from .action_space import ActionSpace
from .annotation import AnnotationStore
from .bc_improvement import BCImprovementTracker
from .curriculum import CurriculumPlanner
from .dataset_registry import DatasetRegistry
from .demo_capture import DemoRecorder
from .deployment import DeploymentManager
from .feature_store import FeatureStore
from .human_review import ReviewQueue
from .imitation_baselines import ImitationModelRegistry
from .input_replay import InputReplayService
from .memory_retrieval import MemoryStore
from .policy_evaluation import OfflineEvaluator
from .reward_modeling import RewardModelBaseline
from .sandbox import SandboxManager
from .sequence_modeling import SequenceModelingService
from .training_pipeline import TrainingPipeline
from .window_capture import WindowCaptureService

from .active_learning import FailureMiningService
from .multi_agent_coordination import CoordinationBus
from .safety_constraints import ConstraintEngine
from .sim2real import CalibrationService
from .task_planning import PlannerService
from .hierarchical_skills import SkillLibrary


class Phase2Registry:
    """Aggregates baseline services for Phase 2 epics."""

    def __init__(self) -> None:
        self.window_capture = WindowCaptureService()
        self.input_replay = InputReplayService()
        self.feature_store = FeatureStore()
        self.demo_capture = DemoRecorder()
        self.annotation = AnnotationStore()
        self.dataset_registry = DatasetRegistry()
        self.imitation_models = ImitationModelRegistry()
        self.training_pipeline = TrainingPipeline()
        self.sequence_modeling = SequenceModelingService()
        self.action_space = ActionSpace()
        self.reward_model = RewardModelBaseline()
        self.policy_evaluator = OfflineEvaluator()
        self.safety_constraints = ConstraintEngine()
        self.sim2real = CalibrationService()
        self.active_learning = FailureMiningService()
        self.sandbox = SandboxManager()
        self.human_review = ReviewQueue()
        self.bc_improvement = BCImprovementTracker()
        self.skills = SkillLibrary()
        self.curriculum = CurriculumPlanner()
        self.multi_agent = CoordinationBus()
        self.task_planning = PlannerService()
        self.memory = MemoryStore()
        self.deployment = DeploymentManager()

    def snapshot(self) -> Dict[str, Any]:
        """Return telemetry snapshots for all registered components."""
        return {
            "window_capture": self.window_capture.telemetry.snapshot(),
            "input_replay": self.input_replay.telemetry.snapshot(),
            "feature_store": self.feature_store.telemetry.snapshot(),
            "demo_capture": self.demo_capture.telemetry.snapshot(),
            "annotation": self.annotation.telemetry.snapshot(),
            "dataset_registry": self.dataset_registry.telemetry.snapshot(),
            "imitation_models": self.imitation_models.telemetry.snapshot(),
            "training_pipeline": self.training_pipeline.telemetry.snapshot(),
            "sequence_modeling": self.sequence_modeling.telemetry.snapshot(),
            "action_space": self.action_space.telemetry.snapshot(),
            "reward_model": self.reward_model.telemetry.snapshot(),
            "policy_evaluator": self.policy_evaluator.telemetry.snapshot(),
            "safety_constraints": self.safety_constraints.telemetry.snapshot(),
            "sim2real": self.sim2real.telemetry.snapshot(),
            "active_learning": self.active_learning.telemetry.snapshot(),
            "sandbox": self.sandbox.telemetry.snapshot(),
            "human_review": self.human_review.telemetry.snapshot(),
            "bc_improvement": self.bc_improvement.telemetry.snapshot(),
            "skills": self.skills.telemetry.snapshot(),
            "curriculum": self.curriculum.telemetry.snapshot(),
            "multi_agent": self.multi_agent.telemetry.snapshot(),
            "task_planning": self.task_planning.telemetry.snapshot(),
            "memory": self.memory.telemetry.snapshot(),
            "deployment": self.deployment.telemetry.snapshot(),
        }


_REGISTRY: Phase2Registry | None = None


def get_phase2_registry() -> Phase2Registry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = Phase2Registry()
    return _REGISTRY
