"""Enhanced game state capture system for recording sessions."""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Optional

from loguru import logger

from .screenshot import ScreenshotCapture, ScreenshotCaptureConfig

try:  # pragma: no cover - optional dependency
    import psutil

    PSUTIL_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    psutil = None
    PSUTIL_AVAILABLE = False


@dataclass
class GameStateCaptureConfig:
    output_dir: Path = Path("artifacts/game_automation/state_capture")
    target_fps: float = 2.0
    capture_screenshots: bool = True
    capture_input_state: bool = True
    capture_performance: bool = True
    screenshot_format: str = "png"
    allow_screenshots: bool = True
    queue_size: int = 500


@dataclass
class GameStateFrame:
    frame_id: str
    timestamp: float
    game_state: Dict[str, Any]
    input_state: Dict[str, Any]
    performance: Dict[str, Any]
    screenshot: Optional[Dict[str, Any]] = None

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


class GameStateCapture:
    """Capture comprehensive game state (screens, inputs, perf) asynchronously."""

    def __init__(
        self,
        adapter: Any,
        config: Optional[GameStateCaptureConfig] = None,
        input_state_provider: Optional[Callable[[], Any]] = None,
        performance_provider: Optional[Callable[[], Any]] = None,
    ) -> None:
        self.adapter = adapter
        self.config = config or GameStateCaptureConfig()
        self.capture_queue: asyncio.Queue = asyncio.Queue(maxsize=self.config.queue_size)
        self.is_recording = False
        self.session_id: Optional[str] = None
        self.session_dir: Optional[Path] = None
        self.frames_dir: Optional[Path] = None
        self.frames_path: Optional[Path] = None
        self.metadata_path: Optional[Path] = None
        self._screenshot_capture: Optional[ScreenshotCapture] = None
        self._tasks: list[asyncio.Task] = []
        self._latest: Dict[str, Any] = {}
        self._latest_lock = asyncio.Lock()
        self._frame_count = 0
        self._dropped_frames = 0
        self._errors: list[str] = []
        self._start_time: Optional[str] = None
        self._input_state_provider = input_state_provider
        self._performance_provider = performance_provider

    async def start_recording(
        self, session_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        if self.is_recording:
            return {"success": False, "error": "Recording already in progress"}

        self.session_id = session_id
        self.session_dir = Path(self.config.output_dir) / session_id
        self.frames_dir = self.session_dir / "frames"
        self.frames_dir.mkdir(parents=True, exist_ok=True)
        self.frames_path = self.session_dir / "frames.jsonl"
        self.metadata_path = self.session_dir / "metadata.json"
        self._frame_count = 0
        self._dropped_frames = 0
        self._errors = []

        if self.config.capture_screenshots and self.config.allow_screenshots:
            self._screenshot_capture = ScreenshotCapture(
                ScreenshotCaptureConfig(
                    output_dir=self.frames_dir,
                    image_format=self.config.screenshot_format,
                    allow_screenshots=self.config.allow_screenshots,
                )
            )
        else:
            self._screenshot_capture = None

        self.is_recording = True
        self._latest = {}

        self._start_time = datetime.utcnow().isoformat()
        session_metadata = {
            "session_id": session_id,
            "start_time": self._start_time,
            "target_fps": self.config.target_fps,
            "capture_screenshots": self.config.capture_screenshots,
            "capture_input_state": self.config.capture_input_state,
            "capture_performance": self.config.capture_performance,
            "metadata": metadata or {},
        }

        self._tasks = [
            asyncio.create_task(self._capture_game_state()),
            asyncio.create_task(self._capture_input_state()),
            asyncio.create_task(self._capture_performance()),
            asyncio.create_task(self._capture_screenshots()),
            asyncio.create_task(self._record_frames()),
        ]

        logger.info(f"🎥 Game state recording started: {session_id}")
        return {
            "success": True,
            "session_id": session_id,
            "output_dir": str(self.session_dir),
            "frames_path": str(self.frames_path),
            "metadata": session_metadata,
        }

    async def stop_recording(self) -> Dict[str, Any]:
        if not self.is_recording:
            return {"success": False, "error": "No active recording"}

        self.is_recording = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        end_time = datetime.utcnow().isoformat()
        metadata = {
            "session_id": self.session_id,
            "start_time": self._start_time,
            "end_time": end_time,
            "frames": self._frame_count,
            "dropped_frames": self._dropped_frames,
            "errors": self._errors,
        }
        if self.metadata_path:
            self.metadata_path.write_text(json.dumps(metadata, indent=2))

        logger.success(
            f"✅ Game state recording stopped: {self.session_id} ({self._frame_count} frames)"
        )
        return {"success": True, **metadata}

    def status(self) -> Dict[str, Any]:
        return {
            "recording": self.is_recording,
            "session_id": self.session_id,
            "frames": self._frame_count,
            "dropped_frames": self._dropped_frames,
            "output_dir": str(self.session_dir) if self.session_dir else None,
        }

    async def _capture_game_state(self) -> None:
        interval = self._interval()
        while self.is_recording:
            start = time.perf_counter()
            try:
                state = await self._fetch_game_state()
                async with self._latest_lock:
                    self._latest["game_state"] = state
            except Exception as exc:  # pragma: no cover - guard rails
                self._errors.append(f"game_state:{exc}")
                logger.warning(f"State capture failed: {exc}")
            await self._sleep_remaining(start, interval)

    async def _capture_input_state(self) -> None:
        interval = self._interval()
        while self.is_recording:
            start = time.perf_counter()
            try:
                state = {}
                if self.config.capture_input_state and self._input_state_provider:
                    candidate = self._input_state_provider()
                    if asyncio.iscoroutine(candidate):
                        candidate = await candidate
                    state = candidate or {}
                async with self._latest_lock:
                    self._latest["input_state"] = state
            except Exception as exc:  # pragma: no cover - guard rails
                self._errors.append(f"input_state:{exc}")
                logger.warning(f"Input state capture failed: {exc}")
            await self._sleep_remaining(start, interval)

    async def _capture_performance(self) -> None:
        interval = max(1.0, self._interval())
        while self.is_recording:
            start = time.perf_counter()
            try:
                snapshot = self._default_performance_snapshot()
                if self.config.capture_performance and self._performance_provider:
                    candidate = self._performance_provider()
                    if asyncio.iscoroutine(candidate):
                        candidate = await candidate
                    if isinstance(candidate, dict):
                        snapshot.update(candidate)
                async with self._latest_lock:
                    self._latest["performance"] = snapshot
            except Exception as exc:  # pragma: no cover - guard rails
                self._errors.append(f"performance:{exc}")
                logger.warning(f"Performance capture failed: {exc}")
            await self._sleep_remaining(start, interval)

    async def _capture_screenshots(self) -> None:
        if not self.config.capture_screenshots or self._screenshot_capture is None:
            return
        interval = self._interval()
        while self.is_recording:
            start = time.perf_counter()
            try:
                frame = await asyncio.to_thread(self._screenshot_capture.capture_metadata)
                async with self._latest_lock:
                    self._latest["screenshot"] = frame
            except Exception as exc:  # pragma: no cover - guard rails
                self._errors.append(f"screenshot:{exc}")
                logger.warning(f"Screenshot capture failed: {exc}")
            await self._sleep_remaining(start, interval)

    async def _record_frames(self) -> None:
        interval = self._interval()
        while self.is_recording:
            start = time.perf_counter()
            async with self._latest_lock:
                snapshot = dict(self._latest)
            frame_id = f"frame_{self._frame_count:06d}"
            frame = GameStateFrame(
                frame_id=frame_id,
                timestamp=time.time(),
                game_state=self._normalize_state(snapshot.get("game_state")),
                input_state=self._normalize_state(snapshot.get("input_state")),
                performance=self._normalize_state(snapshot.get("performance")),
                screenshot=snapshot.get("screenshot"),
            )
            self._write_frame(frame)
            try:
                self.capture_queue.put_nowait(frame.as_dict())
            except asyncio.QueueFull:
                self._dropped_frames += 1
            self._frame_count += 1
            await self._sleep_remaining(start, interval)

    async def _fetch_game_state(self) -> Dict[str, Any]:
        if hasattr(self.adapter, "get_game_state"):
            response = await self.adapter.get_game_state()
        elif hasattr(self.adapter, "get_state"):
            response = await self.adapter.get_state()
        else:
            response = {}
        if isinstance(response, dict) and "data" in response:
            return response.get("data") or {}
        return response if isinstance(response, dict) else {"state": response}

    def _write_frame(self, frame: GameStateFrame) -> None:
        if not self.frames_path:
            return
        try:
            with self.frames_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(frame.as_dict()) + "\n")
        except Exception as exc:
            self._errors.append(f"frame_write:{exc}")
            logger.warning(f"Failed to write frame: {exc}")

    @staticmethod
    def _normalize_state(value: Any) -> Dict[str, Any]:
        if value is None:
            return {}
        if isinstance(value, dict):
            return value
        if hasattr(value, "to_dict"):
            try:
                return value.to_dict()
            except Exception:
                return {"value": str(value)}
        if hasattr(value, "__dict__"):
            return dict(value.__dict__)
        return {"value": value}

    def _interval(self) -> float:
        fps = self.config.target_fps if self.config.target_fps > 0 else 1.0
        return 1.0 / fps

    @staticmethod
    async def _sleep_remaining(start: float, interval: float) -> None:
        elapsed = time.perf_counter() - start
        remaining = interval - elapsed
        if remaining > 0:
            await asyncio.sleep(remaining)

    @staticmethod
    def _default_performance_snapshot() -> Dict[str, Any]:
        snapshot = {"timestamp": time.time()}
        if not PSUTIL_AVAILABLE:
            return snapshot
        try:
            process = psutil.Process()
            snapshot.update(
                {
                    "cpu_percent": process.cpu_percent(interval=None),
                    "memory_rss": process.memory_info().rss,
                    "threads": process.num_threads(),
                }
            )
        except Exception:
            return snapshot
        return snapshot
