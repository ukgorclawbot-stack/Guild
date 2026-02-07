"""Screenshot capture utilities for game automation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

from loguru import logger

try:
    from PIL import Image, ImageGrab

    PIL_AVAILABLE = True
except Exception:  # pragma: no cover - depends on environment
    PIL_AVAILABLE = False
    Image = None
    ImageGrab = None


@dataclass
class ScreenshotCaptureConfig:
    output_dir: Path = Path("artifacts/game_automation/screenshots")
    region: Optional[Tuple[int, int, int, int]] = None  # (x, y, width, height)
    image_format: str = "png"
    allow_screenshots: bool = True


@dataclass
class ScreenshotFrame:
    timestamp: float
    path: Optional[Path]
    width: int
    height: int
    format: str


class ScreenshotCapture:
    """Capture screenshots for trainer data collection."""

    def __init__(self, config: Optional[ScreenshotCaptureConfig] = None):
        self.config = config or ScreenshotCaptureConfig()
        self.config.output_dir = Path(self.config.output_dir)

    def _ensure_output_dir(self) -> None:
        self.config.output_dir.mkdir(parents=True, exist_ok=True)

    def _grab_image(self, region: Optional[Tuple[int, int, int, int]] = None):
        if not self.config.allow_screenshots:
            logger.warning("Screenshot capture disabled by configuration")
            return None
        if not PIL_AVAILABLE:
            logger.error("Pillow not available; cannot capture screenshots")
            return None

        capture_region = region or self.config.region
        if capture_region is None:
            return ImageGrab.grab()

        x, y, width, height = capture_region
        bbox = (x, y, x + width, y + height)
        return ImageGrab.grab(bbox=bbox)

    def capture_to_bytes(
        self, region: Optional[Tuple[int, int, int, int]] = None
    ) -> Optional[bytes]:
        image = self._grab_image(region=region)
        if image is None:
            return None
        fmt = self.config.image_format.upper()
        buffer = BytesIO()
        image.save(buffer, format=fmt)
        return buffer.getvalue()

    def capture_to_file(
        self,
        filename: Optional[str] = None,
        region: Optional[Tuple[int, int, int, int]] = None,
    ) -> Optional[ScreenshotFrame]:
        image = self._grab_image(region=region)
        if image is None:
            return None

        self._ensure_output_dir()
        timestamp = datetime.utcnow().timestamp()
        fmt = self.config.image_format.lower()
        if filename is None:
            filename = f"frame_{int(timestamp * 1000)}.{fmt}"
        path = self.config.output_dir / filename
        image.save(path, format=self.config.image_format.upper())
        width, height = image.size
        logger.debug(f"Captured screenshot -> {path}")
        return ScreenshotFrame(
            timestamp=timestamp,
            path=path,
            width=width,
            height=height,
            format=fmt,
        )

    def capture_metadata(
        self, region: Optional[Tuple[int, int, int, int]] = None
    ) -> Optional[Dict[str, Any]]:
        frame = self.capture_to_file(region=region)
        if frame is None:
            return None
        return {
            "timestamp": frame.timestamp,
            "path": str(frame.path) if frame.path else None,
            "width": frame.width,
            "height": frame.height,
            "format": frame.format,
        }
