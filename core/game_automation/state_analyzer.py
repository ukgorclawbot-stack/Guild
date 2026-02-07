"""Game State Analyzer with optional CV hooks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union

try:  # Optional CV/ML deps
    import cv2  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    cv2 = None

try:  # Optional numerical deps
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    np = None

from .state_types import AudioState, GameEvent, StructuredState, VisualState
from .types import GameState, _utcnow


@dataclass
class StateHistory:
    max_length: int = 1000
    states: List[GameState] = field(default_factory=list)

    def add(self, state: GameState) -> None:
        self.states.append(state)
        if len(self.states) > self.max_length:
            self.states = self.states[-self.max_length :]


class GameStateAnalyzer:
    """Multi-modal analyzer with optional CV/audio feature extraction."""

    def __init__(self, history_limit: int = 1000) -> None:
        self.history = StateHistory(max_length=history_limit)

    def analyze_visual_state(
        self, frame: Union[Dict[str, Any], "np.ndarray", str]
    ) -> VisualState:
        if isinstance(frame, dict):
            frame_id = str(frame.get("frame_id", "frame_0"))
            resolution = str(frame.get("resolution", "")) or "unknown"
            entities = list(frame.get("entities", []))
            ui_elements = list(frame.get("ui_elements", []))
            image = frame.get("image") or frame.get("pixels") or frame.get("frame")
            features = self._extract_visual_features(image)
            if (
                resolution == "unknown"
                and np is not None
                and isinstance(image, np.ndarray)  # type: ignore[arg-type]
            ):
                resolution = f"{image.shape[1]}x{image.shape[0]}"
            confidence = float(frame.get("confidence", 0.0))
            if confidence <= 0.0 and features:
                confidence = 0.8
            return VisualState(
                frame_id=frame_id,
                resolution=resolution,
                entities=entities,
                ui_elements=ui_elements,
                confidence=confidence,
                features=features,
            )

        image = self._load_image(frame)
        resolution = "unknown"
        if np is not None and isinstance(image, np.ndarray):  # type: ignore[arg-type]
            resolution = f"{image.shape[1]}x{image.shape[0]}"
        features = self._extract_visual_features(image)
        return VisualState(
            frame_id="frame_0",
            resolution=resolution,
            entities=[],
            ui_elements=[],
            confidence=0.8 if features else 0.3,
            features=features,
        )

    def analyze_audio_state(
        self, audio: Optional[Dict[str, Any]]
    ) -> Optional[AudioState]:
        if audio is None:
            return None
        cues = list(audio.get("cues", []))
        confidence = float(audio.get("confidence", 0.0))
        features: Dict[str, Any] = {}
        samples = audio.get("samples")
        if samples is not None and np is not None:
            array = np.asarray(samples, dtype=float)
            if array.size:
                rms = float(np.sqrt(np.mean(array**2)))
                peak = float(np.max(np.abs(array)))
                features = {"rms": rms, "peak": peak}
                if confidence <= 0.0:
                    confidence = 0.6
        return AudioState(cues=cues, confidence=confidence, features=features)

    def analyze_structured_state(
        self, structured: Optional[Dict[str, Any]]
    ) -> Optional[StructuredState]:
        if structured is None:
            return None
        return StructuredState(
            data=dict(structured.get("data", structured)),
            confidence=float(structured.get("confidence", 0.0)),
        )

    def fuse_multi_modal_state(self, inputs: Dict[str, Any]) -> GameState:
        visual = inputs.get("visual")
        if isinstance(visual, VisualState):
            visual_state = visual
        else:
            visual_state = self.analyze_visual_state(visual or {})

        audio = inputs.get("audio")
        audio_state = (
            audio if isinstance(audio, AudioState) else self.analyze_audio_state(audio)
        )

        structured = inputs.get("structured")
        structured_state = (
            structured
            if isinstance(structured, StructuredState)
            else self.analyze_structured_state(structured)
        )

        confidence = max(
            visual_state.confidence,
            audio_state.confidence if audio_state else 0.0,
            structured_state.confidence if structured_state else 0.0,
        )

        state = GameState(
            visual=visual_state,
            audio=audio_state,
            structured=structured_state,
            timestamp=_utcnow(),
            confidence=confidence,
            metadata=inputs.get("metadata", {}),
        )
        self.history.add(state)
        return state

    def predict_future_state(
        self, current_state: GameState, horizon: int
    ) -> List[GameState]:
        return [
            GameState(
                visual=current_state.visual,
                audio=current_state.audio,
                structured=current_state.structured,
                timestamp=_utcnow(),
                confidence=current_state.confidence,
                metadata={"prediction_horizon_s": horizon},
            )
        ]

    def detect_game_events(self, state_sequence: List[GameState]) -> List[GameEvent]:
        events: List[GameEvent] = []
        for state in state_sequence:
            for event in state.metadata.get("events", []):
                if isinstance(event, GameEvent):
                    events.append(event)
                else:
                    events.append(
                        GameEvent(
                            event_type=str(event.get("event_type", "unknown")),
                            payload=dict(event.get("payload", {})),
                            confidence=float(event.get("confidence", 0.0)),
                        )
                    )
        return events

    def _load_image(self, frame: Union["np.ndarray", str]) -> Optional["np.ndarray"]:
        if np is None:
            return None
        if isinstance(frame, np.ndarray):
            return frame
        if isinstance(frame, str) and cv2 is not None:
            return cv2.imread(frame)
        return None

    def _extract_visual_features(self, image: Any) -> Dict[str, Any]:
        if cv2 is None or np is None:
            return {}
        if image is None:
            return {}
        try:
            if not isinstance(image, np.ndarray):
                return {}
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 50, 150)
            edge_density = float(edges.mean() / 255.0)
            mean_intensity = float(gray.mean() / 255.0)
            std_intensity = float(gray.std() / 255.0)
            return {
                "edge_density": edge_density,
                "mean_intensity": mean_intensity,
                "std_intensity": std_intensity,
            }
        except Exception:
            return {}
