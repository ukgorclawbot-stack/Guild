"""Baseline orchestration for game automation episodes."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from .environment import EnvironmentAction, EnvironmentModel, EnvironmentObservation


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _default_episode_id() -> str:
    return f"ep_{uuid4().hex[:8]}"


@dataclass
class EpisodeTrace:
    episode_id: str
    started_at: datetime = field(default_factory=_utcnow)
    ended_at: Optional[datetime] = None
    actions: List[EnvironmentAction] = field(default_factory=list)
    observations: List[EnvironmentObservation] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def close(self) -> None:
        self.ended_at = _utcnow()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "actions": [action.to_dict() for action in self.actions],
            "observations": [obs.to_dict() for obs in self.observations],
            "metadata": self.metadata,
        }


class GameAutomationOrchestrator:
    """Minimal orchestration layer to record actions and observations."""

    def __init__(
        self,
        environment_model: Optional[EnvironmentModel] = None,
        max_history: int = 1000,
    ) -> None:
        self.environment_model = environment_model or EnvironmentModel()
        self.max_history = max(1, max_history)
        self.active_episode: Optional[EpisodeTrace] = None
        self.completed_episodes: List[EpisodeTrace] = []

    def start_episode(
        self,
        episode_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> EpisodeTrace:
        if self.active_episode:
            return self.active_episode
        episode = EpisodeTrace(
            episode_id=episode_id or _default_episode_id(),
            metadata=metadata or {},
        )
        self.active_episode = episode
        return episode

    def stop_episode(self) -> Optional[EpisodeTrace]:
        if not self.active_episode:
            return None
        self.active_episode.close()
        episode = self.active_episode
        self.completed_episodes.append(episode)
        self.active_episode = None
        return episode

    def record_action(
        self,
        action_type: str,
        parameters: Optional[Dict[str, Any]] = None,
        action_id: Optional[str] = None,
    ) -> EnvironmentAction:
        if not self.active_episode:
            self.start_episode()
        action = EnvironmentAction(
            action_id=action_id or f"act_{uuid4().hex[:8]}",
            action_type=action_type,
            parameters=parameters or {},
        )
        if self.active_episode:
            self.active_episode.actions.append(action)
            if len(self.active_episode.actions) > self.max_history:
                self.active_episode.actions = self.active_episode.actions[
                    -self.max_history :
                ]
        return action

    def record_observation(self, raw_state: Dict[str, Any]) -> EnvironmentObservation:
        if not self.active_episode:
            self.start_episode()
        observation = self.environment_model.update_from_raw_state(raw_state)
        if self.active_episode:
            self.active_episode.observations.append(observation)
            if len(self.active_episode.observations) > self.max_history:
                self.active_episode.observations = self.active_episode.observations[
                    -self.max_history :
                ]
        return observation

    def snapshot(self) -> Dict[str, Any]:
        return {
            "active_episode": (
                self.active_episode.to_dict() if self.active_episode else None
            ),
            "completed_episodes": [
                episode.to_dict() for episode in self.completed_episodes
            ],
        }
