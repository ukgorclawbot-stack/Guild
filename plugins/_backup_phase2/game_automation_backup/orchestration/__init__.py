"""Orchestration helpers for game automation."""

from .ipc import register_game_ipc
from .registry import build_trainer_config, list_trainers
from .bootstrap import build_adapter, build_locomotion, load_routes

__all__ = [
    "register_game_ipc",
    "build_trainer_config",
    "list_trainers",
    "build_adapter",
    "build_locomotion",
    "load_routes",
]
