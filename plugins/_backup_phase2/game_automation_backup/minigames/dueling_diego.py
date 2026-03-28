"""Compatibility shim for Dueling Diego trainer."""

from ..trainers.dueling_diego import (
    DuelingDiegoTrainer,
    DuelingDiegoConfig,
)
from ..state.parsers import parse_dueling_diego_state

__all__ = ["DuelingDiegoTrainer", "DuelingDiegoConfig", "parse_dueling_diego_state"]
