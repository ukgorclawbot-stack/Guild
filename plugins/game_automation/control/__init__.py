"""Control primitives for game automation."""

from .locomotion import LocomotionController, Route, Waypoint
from .validation import (
    ActionSpec,
    ActionValidationIssue,
    ActionValidationResult,
    ActionValidator,
    build_basic_action_specs,
    choices_validator,
    non_empty_string,
    require_any_fields,
    range_validator,
)

__all__ = [
    "LocomotionController",
    "Route",
    "Waypoint",
    "ActionSpec",
    "ActionValidationIssue",
    "ActionValidationResult",
    "ActionValidator",
    "build_basic_action_specs",
    "choices_validator",
    "non_empty_string",
    "require_any_fields",
    "range_validator",
]
