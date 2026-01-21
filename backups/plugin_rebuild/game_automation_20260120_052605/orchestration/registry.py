"""Trainer registry helpers."""

from typing import Dict, Any

from ..trainers import TRAINERS, get_trainer, MinigameConfig


def build_trainer_config(difficulty: str, kwargs: Dict[str, Any]) -> MinigameConfig:
    return MinigameConfig(difficulty=difficulty, **kwargs)


def list_trainers() -> Dict[str, Any]:
    return {
        "available": list(TRAINERS.keys()),
        "registry": TRAINERS,
    }
