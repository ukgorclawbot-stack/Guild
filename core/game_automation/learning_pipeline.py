"""Learning pipeline with optional ML hooks."""

from __future__ import annotations

from typing import Any, Dict, List

try:  # Optional numerical/ML deps
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    np = None

try:  # Optional torch support
    import torch  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    torch = None

from .types import ModelMetadata, PerformanceFeedback, _default_id


class LearningPipeline:
    """Learning pipeline with optional behavioral cloning hooks."""

    def __init__(self) -> None:
        self._training_runs = 0
        self._last_model_id: str | None = None

    def learn_from_demonstrations(self, demos: List[Dict[str, Any]]) -> ModelMetadata:
        metadata = ModelMetadata(model_id=_default_id("demo"))
        metadata.tags.append(f"demo_count:{len(demos)}")

        # Optional torch-based summary statistics
        if torch is not None and demos:
            try:
                inputs = [d.get("inputs", []) for d in demos if "inputs" in d]
                if inputs:
                    tensor = torch.tensor(inputs, dtype=torch.float32)
                    metadata.tags.append("torch:inputs")
                    metadata.tags.append(f"inputs_mean:{tensor.mean().item():.4f}")
            except Exception:
                metadata.tags.append("torch:failed")

        return metadata

    def explore_environment(
        self, environment: Dict[str, Any], policy: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        allowed_actions = policy.get("allowed_actions", [])
        if not isinstance(allowed_actions, list):
            allowed_actions = []
        steps = int(policy.get("steps", len(allowed_actions)))
        return [
            {"action": action, "safe": True, "step": idx}
            for idx, action in enumerate(allowed_actions[: max(0, steps)])
        ]

    def train_model(
        self, experiences: List[Dict[str, Any]], config: Dict[str, Any]
    ) -> ModelMetadata:
        self._training_runs += 1
        metadata = ModelMetadata(model_id=_default_id("train"))
        metadata.tags.append(f"experience_count:{len(experiences)}")
        metadata.tags.append(f"training_run:{self._training_runs}")
        metadata.version = f"0.0.{self._training_runs}"

        if np is not None and experiences:
            try:
                rewards = [e.get("reward", 0.0) for e in experiences]
                avg_reward = float(np.mean(np.asarray(rewards, dtype=float)))
                metadata.tags.append(f"avg_reward:{avg_reward:.3f}")
            except Exception:
                metadata.tags.append("reward_stats:failed")

        self._last_model_id = metadata.model_id
        return metadata

    def transfer_knowledge(self, source_game: str, target_game: str) -> ModelMetadata:
        metadata = ModelMetadata(model_id=_default_id("transfer"))
        metadata.tags.append(f"transfer:{source_game}->{target_game}")
        return metadata

    def evaluate_model(
        self, model: ModelMetadata, test_set: List[Dict[str, Any]]
    ) -> PerformanceFeedback:
        if not test_set:
            return PerformanceFeedback(success_rate=0.0)
        return PerformanceFeedback(success_rate=0.5, reward=0.0)

    def monitor_performance(
        self, feedback: PerformanceFeedback, threshold: float = 0.7
    ) -> bool:
        return feedback.success_rate < threshold

    def trigger_retraining(self, model: ModelMetadata, reason: str) -> ModelMetadata:
        metadata = ModelMetadata(model_id=_default_id("retrain"))
        metadata.tags.append(f"retrain_from:{model.model_id}")
        metadata.tags.append(f"reason:{reason}")
        return metadata

    def update_model(self, model: ModelMetadata) -> None:
        version_parts = model.version.split(".")
        if len(version_parts) == 3 and all(part.isdigit() for part in version_parts):
            major, minor, patch = (int(part) for part in version_parts)
            model.version = f"{major}.{minor}.{patch + 1}"
        else:
            model.version = "0.0.1"
        model.tags.append("updated")
        return None
