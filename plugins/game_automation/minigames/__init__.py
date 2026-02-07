# Minigames Library (Compatibility)
# Game-specific trainers and automation presets for Wizard101

from .base import MinigameTrainer, MinigameConfig
from .dance_game import DanceGameTrainer
from .dueling_diego import DuelingDiegoTrainer
from .fishing import FishingTrainer
from .gardening import GardeningTrainer
from ..trainers import TRAINERS, get_trainer

__all__ = [
    "MinigameTrainer",
    "MinigameConfig",
    "DanceGameTrainer",
    "DuelingDiegoTrainer",
    "FishingTrainer",
    "GardeningTrainer",
    "TRAINERS",
    "get_trainer",
]

# Registry of available minigame trainers
# (Forwarded from trainers registry)
