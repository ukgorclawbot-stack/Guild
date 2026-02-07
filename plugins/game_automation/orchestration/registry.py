"""Trainer registry helpers."""

from typing import Dict, Any, Optional, Type

from ..trainers import TRAINERS, MinigameConfig
from ..trainers.dance_game import DanceGameConfig
from ..trainers.dueling_diego import DuelingDiegoConfig
from ..trainers.fishing import FishingConfig
from ..trainers.gardening import GardeningConfig

TRAINER_CONFIGS: Dict[str, Type[MinigameConfig]] = {
    "dance": DanceGameConfig,
    "pet_dance": DanceGameConfig,
    "dueling_diego": DuelingDiegoConfig,
    "dueling": DuelingDiegoConfig,
    "diego": DuelingDiegoConfig,
    "fishing": FishingConfig,
    "gardening": GardeningConfig,
}


def build_trainer_config(
    difficulty: str, kwargs: Dict[str, Any], name: Optional[str] = None
) -> MinigameConfig:
    config_cls = (
        TRAINER_CONFIGS.get(str(name).lower(), MinigameConfig)
        if name
        else MinigameConfig
    )
    return config_cls(difficulty=difficulty, **kwargs)


def list_trainers() -> Dict[str, Any]:
    return {
        "available": list(TRAINERS.keys()),
        "registry": TRAINERS,
    }
