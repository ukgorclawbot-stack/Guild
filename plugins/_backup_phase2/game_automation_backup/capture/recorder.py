"""State/action recorder for trainer data collection."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from loguru import logger

from .screenshot import ScreenshotCapture, ScreenshotCaptureConfig

if TYPE_CHECKING:
    from ..control.validation import ActionValidator


@dataclass
class StateActionRecorderConfig:
    output_dir: Path = Path("artifacts/game_automation/episodes")
    fps: float = 2.0
    capture_screenshots: bool = True
    validate_actions: bool = False
    action_validator: Optional["ActionValidator"] = None
    screenshot_config: ScreenshotCaptureConfig = field(
        default_factory=ScreenshotCaptureConfig
    )


class StateActionRecorder:
    """Records synchronized game state + action + screenshot frames."""

    def __init__(
        self, episode_name: str, config: Optional[StateActionRecorderConfig] = None
    ):
        self.episode_name = episode_name
        self.config = config or StateActionRecorderConfig()
        self.episode_dir = Path(self.config.output_dir) / episode_name
        self.frames_dir = self.episode_dir / "frames"
        self.frames_dir.mkdir(parents=True, exist_ok=True)

        if self.config.capture_screenshots:
            self.screenshot = ScreenshotCapture(
                ScreenshotCaptureConfig(
                    output_dir=self.frames_dir,
                    region=self.config.screenshot_config.region,
                    image_format=self.config.screenshot_config.image_format,
                    allow_screenshots=self.config.screenshot_config.allow_screenshots,
                )
            )
        else:
            self.screenshot = None

        self.is_recording = False
        self.frame_count = 0
        self.episode_data: Dict[str, Any] = {
            "episode_id": episode_name,
            "start_time": None,
            "end_time": None,
            "frames": [],
        }

    def start(self) -> None:
        self.is_recording = True
        self.episode_data["start_time"] = datetime.utcnow().isoformat()
        logger.info(f"🎬 Recording started: {self.episode_name}")

    def stop(self) -> str:
        self.is_recording = False
        self.episode_data["end_time"] = datetime.utcnow().isoformat()
        metadata_path = self.episode_dir / "metadata.json"
        metadata_path.write_text(json.dumps(self.episode_data, indent=2))
        logger.success(f"✅ Episode saved: {self.frame_count} frames → {metadata_path}")
        return str(metadata_path)

    def record_frame(
        self,
        game_state: Dict[str, Any],
        action: Dict[str, Any],
        screenshot_bytes: Optional[bytes] = None,
    ) -> None:
        if not self.is_recording:
            return

        frame_id = f"frame_{self.frame_count:06d}"
        screenshot_path = None
        validation_result = None

        if self.config.validate_actions and self.config.action_validator:
            validation_result = self.config.action_validator.validate(action)
            if not validation_result.is_valid:
                logger.warning(
                    f"Action validation failed for {frame_id}: "
                    f"{len(validation_result.errors)} errors"
                )

        if self.config.capture_screenshots:
            if screenshot_bytes:
                screenshot_path = self.frames_dir / f"{frame_id}.png"
                screenshot_path.write_bytes(screenshot_bytes)
            elif self.screenshot is not None:
                captured = self.screenshot.capture_to_file(filename=f"{frame_id}.png")
                screenshot_path = captured.path if captured else None

        frame_entry = {
            "frame_id": frame_id,
            "timestamp": time.time(),
            "screenshot_path": str(screenshot_path) if screenshot_path else None,
            "game_state": game_state,
            "action": action,
        }
        if validation_result is not None:
            frame_entry["action_validation"] = validation_result.as_dict()

        self.episode_data["frames"].append(frame_entry)
        self.frame_count += 1

        if self.frame_count % 10 == 0:
            logger.debug(f"Captured {self.frame_count} frames")

    def record_batch(self, frames: List[Dict[str, Any]]) -> None:
        for frame in frames:
            self.record_frame(
                game_state=frame.get("game_state", {}),
                action=frame.get("action", {}),
                screenshot_bytes=frame.get("screenshot_bytes"),
            )
