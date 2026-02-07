"""Trainer interfaces and registry shims."""

from .base import MinigameTrainer, MinigameConfig, TrainerState
from .dance_game import DanceGameTrainer
from .dueling_diego import DuelingDiegoTrainer
from .fishing import FishingTrainer
from .gardening import GardeningTrainer

TRAINERS = {
    "dance": DanceGameTrainer,
    "pet_dance": DanceGameTrainer,
    "dueling_diego": DuelingDiegoTrainer,
    "dueling": DuelingDiegoTrainer,
    "diego": DuelingDiegoTrainer,
    "fishing": FishingTrainer,
    "gardening": GardeningTrainer,
}


def get_trainer(name: str):
    trainer = TRAINERS.get(name.lower())
    if not trainer:
        available = ", ".join(TRAINERS.keys())
        raise ValueError(f"Unknown trainer '{name}'. Available: {available}")
    return trainer


__all__ = [
    "MinigameTrainer",
    "MinigameConfig",
    "TrainerState",
    "DanceGameTrainer",
    "DuelingDiegoTrainer",
    "FishingTrainer",
    "GardeningTrainer",
    "TRAINERS",
    "get_trainer",
]
