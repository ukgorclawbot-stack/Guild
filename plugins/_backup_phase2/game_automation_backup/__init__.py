# Game Automation Plugin Package
# Provides unified interface for Wizard101 automation libraries

try:
    from .plugin import GameAutomationPlugin
except ImportError:  # pragma: no cover - optional legacy class
    GameAutomationPlugin = None
from .control import (
    LocomotionController,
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
from .adapters.wizard import Wizard101Adapter
from .capture import (
    ScreenshotCapture,
    ScreenshotCaptureConfig,
    ScreenshotFrame,
    StateActionRecorder,
    StateActionRecorderConfig,
    GameStateCapture,
    GameStateCaptureConfig,
    GameStateFrame,
)

__all__ = [
    "GameAutomationPlugin",
    "LocomotionController",
    "ActionSpec",
    "ActionValidationIssue",
    "ActionValidationResult",
    "ActionValidator",
    "build_basic_action_specs",
    "choices_validator",
    "non_empty_string",
    "require_any_fields",
    "range_validator",
    "Wizard101Adapter",
    "ScreenshotCapture",
    "ScreenshotCaptureConfig",
    "ScreenshotFrame",
    "StateActionRecorder",
    "StateActionRecorderConfig",
    "GameStateCapture",
    "GameStateCaptureConfig",
    "GameStateFrame",
]
