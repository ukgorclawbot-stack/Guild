"""Function-level capability wrappers for game automation."""

from .registry import Capability, CapabilityRegistry
from .input import InputCapabilities
from .view import ViewCapabilities
from .interaction import InteractionCapabilities
from .trainers import TrainerCapabilities

__all__ = [
    "Capability",
    "CapabilityRegistry",
    "InputCapabilities",
    "ViewCapabilities",
    "InteractionCapabilities",
    "TrainerCapabilities",
]
