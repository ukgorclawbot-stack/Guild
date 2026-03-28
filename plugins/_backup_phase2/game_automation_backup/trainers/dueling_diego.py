"""
Dueling Diego Trainer - Wizard101 Duel Minigame Automation

Automates the Dueling Diego trainer by reacting to on-screen prompts.
The trainer uses Maelstrom state snapshots when available, and falls
back to prompt tokens if only coarse data is available.
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass, field
import asyncio

from .base import MinigameTrainer, MinigameConfig, TrainerState
from ..state.parsers import parse_dueling_diego_state


@dataclass
class DuelingDiegoConfig(MinigameConfig):
    """Configuration for the Dueling Diego trainer."""

    pre_press_offset_ms: int = 40
    prompt_timeout_ms: int = 1500
    event_history_ms: int = 2500
    default_window_ms: int = 220
    poll_interval_ms: int = 75
    post_action_delay_ms: int = 60
    press_duration_ms: int = 60
    max_prompts_per_round: int = 80
    max_events_per_round: int = 120
    barrel_window_ms_per_px: float = 0.0
    shield_window_ms_per_px: float = 0.0
    bat_window_ms_per_px: float = 0.0
    action_key_map: Dict[str, str] = field(
        default_factory=lambda: {
            "left": "LEFT",
            "right": "RIGHT",
            "attack_high": "A",
            "attack_mid": "S",
            "attack_low": "D",
            "high": "A",
            "mid": "S",
            "middle": "S",
            "low": "D",
            "up": "A",
            "down": "D",
            "slash": "S",
            "thrust": "A",
            "block": "S",
            "deflect": "S",
            "parry": "S",
            "dodge": "SPACE",
            "jump": "SPACE",
        }
    )
    event_action_map: Dict[str, str] = field(
        default_factory=lambda: {
            "barrel_hop": "jump",
            "barrel": "jump",
            "rolling_barrel": "jump",
            "arrow": "jump",
            "arrow_incoming": "jump",
            "spear": "jump",
            "spear_incoming": "jump",
            "bottle": "jump",
            "bottle_incoming": "jump",
            "spike": "jump",
            "falling_spike": "jump",
            "stalactite": "jump",
            "bat": "attack_mid",
            "shield_high": "attack_low",
            "shield_low": "attack_high",
            "shield": "attack_mid",
            "swing": "deflect",
            "pirate_swing": "deflect",
            "enemy_attack": "deflect",
            "pirate_sword_raise": "attack_mid",
            "gobbler": "attack_mid",
            "gobbler_pirate": "attack_mid",
            "fire_elf": "attack_low",
            "snake": "attack_low",
            "nose_goblin": "attack_mid",
            "nose_goblin_shaman": "attack_mid",
            "ghoul": "attack_mid",
            "bomber_skeleton": "attack_mid",
            "roberto": "deflect",
        }
    )
    action_click_map: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    state_profile: Optional[str] = "dueling_diego"
    state_config_path: Optional[str] = None


class DuelingDiegoTrainer(MinigameTrainer):
    """
    Trainer for the Wizard101 Dueling Diego minigame.

    Usage via game_automation IPC:
        game.trainer.start name=dueling_diego difficulty=medium
        game.trainer.stop name=dueling_diego
        game.trainer.status name=dueling_diego
    """

    TRAINER_NAME = "dueling_diego"
    TRAINER_VERSION = "0.2.0"

    def __init__(
        self, config: Optional[DuelingDiegoConfig] = None, wizard_adapter: Any = None
    ):
        resolved = config or DuelingDiegoConfig()
        super().__init__(resolved, wizard_adapter)
        self.config: DuelingDiegoConfig = resolved
        self._prompt_history: Dict[str, float] = {}
        self._event_history: Dict[str, float] = {}
        self._event_queue: list[Dict[str, Any]] = []

    async def _main_loop(self):
        """Main Dueling Diego automation loop."""
        self.log("Dueling Diego loop started", "info")
        round_start = asyncio.get_event_loop().time()

        try:
            while self._state == TrainerState.RUNNING:
                while self._state == TrainerState.PAUSED:
                    await asyncio.sleep(0.1)

                if self._state != TrainerState.RUNNING:
                    break

                game_state = await self._detect_game_state()

                if "score" in game_state:
                    self._score = max(self._score, int(game_state.get("score", 0)))

                if game_state.get("game_over"):
                    self.log(f"Game over - Score: {self._score}", "info")
                    self._attempts += 1
                    if game_state.get("success"):
                        self._successes += 1

                    if (
                        self.config.auto_retry
                        and self._attempts < self.config.max_retries
                    ):
                        await self._start_new_round()
                        round_start = asyncio.get_event_loop().time()
                        continue
                    break

                prompts = list(game_state.get("prompts", []))
                events = list(game_state.get("events", []))
                state_now_ms = game_state.get("now_ms")
                now = asyncio.get_event_loop().time()
                self._prune_prompt_history(now)
                self._prune_event_history(now)

                if events:
                    self._schedule_events(events, now, state_now_ms)
                    await self._process_event_queue(now)

                if not prompts:
                    await asyncio.sleep(self.config.poll_interval_ms / 1000.0)
                    continue

                for prompt in prompts:
                    action = prompt.get("action") if isinstance(prompt, dict) else None
                    if not action:
                        continue
                    if not self._prompt_ready(prompt):
                        continue

                    prompt_key = self._prompt_key(prompt)
                    if prompt_key in self._prompt_history:
                        continue

                    success = await self._execute_action(action, prompt=prompt)
                    self._attempts += 1
                    if success:
                        self._successes += 1
                    self._prompt_history[prompt_key] = now

                    if self._attempts >= self.config.max_prompts_per_round:
                        self.log("Max prompt count reached", "warning")
                        self._state = TrainerState.ERROR
                        break

                    await asyncio.sleep(self.config.post_action_delay_ms / 1000.0)

                await asyncio.sleep(self.config.poll_interval_ms / 1000.0)

        except Exception as exc:
            self._state = TrainerState.ERROR
            self.log(f"Loop error: {exc}", "error")

        self.log(f"Dueling Diego loop ended - Final score: {self._score}", "info")

    async def _detect_game_state(self) -> Dict[str, Any]:
        """Detect Dueling Diego state via Maelstrom."""
        if not self.adapter:
            return {"prompts": [], "game_over": False, "success": False, "score": 0}

        try:
            state = await self.adapter.get_game_state(
                profile=self.config.state_profile,
                config_path=self.config.state_config_path,
            )
            raw_state = None
            if isinstance(state, dict):
                if state.get("success"):
                    raw_state = state.get("data") or state
                else:
                    raw_state = state.get("data") or {}
            if not isinstance(raw_state, dict):
                raw_state = {}
            return parse_dueling_diego_state(raw_state)
        except Exception as exc:
            self.log(f"Detection error: {exc}", "error")
            return {"prompts": [], "game_over": False, "success": False}

    async def _execute_action(self, action: str, **kwargs) -> bool:
        """Execute a Dueling Diego action via keypress or click."""
        action_key = action.lower().strip()
        prompt = kwargs.get("prompt") if kwargs else None

        if action_key in self.config.action_key_map:
            key = self.config.action_key_map[action_key]
            if self.adapter:
                result = await self.adapter.send_key(
                    key, self.config.press_duration_ms / 1000.0
                )
                self.log(
                    f"Pressed {action_key} ({key}) -> {result.get('success')}", "debug"
                )
                return result.get("success", False)
            self.log(f"[MOCK] Would press {action_key} ({key})", "debug")
            return True

        click_payload: Dict[str, Any] = {}
        if action_key in self.config.action_click_map:
            click_payload.update(self.config.action_click_map[action_key])
        if isinstance(prompt, dict):
            if "x" in prompt and "y" in prompt:
                click_payload.setdefault("x", prompt.get("x"))
                click_payload.setdefault("y", prompt.get("y"))
            if "template" in prompt:
                click_payload.setdefault("element", prompt.get("template"))
            if "selector" in prompt:
                click_payload.setdefault("selector", prompt.get("selector"))

        if click_payload and self.adapter:
            result = await self.adapter.click(**click_payload)
            self.log(f"Clicked for {action_key} -> {result.get('success')}", "debug")
            return result.get("success", False)
        if click_payload:
            self.log(f"[MOCK] Would click for {action_key}: {click_payload}", "debug")
            return True

        self.log(f"No action mapping for '{action_key}'", "warning")
        return False

    def _prompt_key(self, prompt: Dict[str, Any]) -> str:
        if "id" in prompt:
            return f"id:{prompt['id']}"
        if "index" in prompt:
            return f"{prompt.get('action')}:{prompt.get('index')}"
        raw = prompt.get("raw") or ""
        return f"{prompt.get('action')}:{raw}"

    def _event_key(self, event: Dict[str, Any]) -> str:
        if "id" in event:
            return f"id:{event['id']}"
        if "target" in event and "type" in event:
            return f"{event.get('type')}:{event.get('target')}"
        if "template" in event and "match_index" in event:
            return f"{event.get('type')}:{event.get('template')}:{event.get('match_index')}"
        if "x" in event and "y" in event:
            return f"{event.get('type')}:{event.get('x')}:{event.get('y')}"
        raw = event.get("raw") or ""
        return f"{event.get('type')}:{raw}"

    def _prompt_ready(self, prompt: Dict[str, Any]) -> bool:
        ready = prompt.get("ready", True)
        if ready:
            return True
        due_in_ms = prompt.get("due_in_ms")
        if due_in_ms is None:
            return False
        return int(due_in_ms) <= int(self.config.reaction_offset_ms)

    def _prune_prompt_history(self, now: float) -> None:
        ttl = self.config.prompt_timeout_ms / 1000.0
        stale = [key for key, ts in self._prompt_history.items() if now - ts > ttl]
        for key in stale:
            self._prompt_history.pop(key, None)

    def _prune_event_history(self, now: float) -> None:
        ttl = self.config.event_history_ms / 1000.0
        stale = [key for key, ts in self._event_history.items() if now - ts > ttl]
        for key in stale:
            self._event_history.pop(key, None)
        self._event_queue = [
            event
            for event in self._event_queue
            if now - event.get("queued_at", 0) <= ttl
        ]

    def _schedule_events(
        self,
        events: list[Dict[str, Any]],
        now: float,
        state_now_ms: Optional[int],
    ) -> None:
        for event in events:
            if not isinstance(event, dict):
                continue
            event_key = self._event_key(event)
            if event_key in self._event_history:
                continue
            if any(item.get("key") == event_key for item in self._event_queue):
                continue

            action = event.get("action")
            if not action:
                action = self._infer_action_from_event(event)
                if action:
                    event["action"] = action

            execute_at, window_ms = self._compute_event_schedule(
                event, now, state_now_ms
            )
            if execute_at is None:
                continue

            self._event_queue.append(
                {
                    "key": event_key,
                    "event": event,
                    "execute_at": execute_at,
                    "window_ms": window_ms,
                    "queued_at": now,
                }
            )

    async def _process_event_queue(self, now: float) -> None:
        if not self._event_queue:
            return

        self._event_queue.sort(key=lambda item: item.get("execute_at", now))
        processed = 0
        while self._event_queue and self._event_queue[0]["execute_at"] <= now:
            item = self._event_queue.pop(0)
            event = item["event"]
            window_ms = item.get("window_ms", self.config.default_window_ms)
            if now - item["execute_at"] > (window_ms / 1000.0):
                self._event_history[item["key"]] = now
                continue

            action = event.get("action")
            if action:
                success = await self._execute_action(action, prompt=event)
                self._attempts += 1
                if success:
                    self._successes += 1
                self._event_history[item["key"]] = now
                processed += 1
                if processed >= self.config.max_events_per_round:
                    self.log("Max event count reached", "warning")
                    self._state = TrainerState.ERROR
                    break

        if processed:
            await asyncio.sleep(self.config.post_action_delay_ms / 1000.0)

    def _compute_event_schedule(
        self,
        event: Dict[str, Any],
        now: float,
        state_now_ms: Optional[int],
    ) -> tuple[Optional[float], int]:
        eta_ms = event.get("eta_ms")
        trigger_at_ms = event.get("trigger_at_ms")
        swing_delay_ms = int(event.get("swing_delay_ms") or 0)

        if trigger_at_ms is not None:
            if state_now_ms is not None:
                eta_ms = int(trigger_at_ms) - int(state_now_ms)
            else:
                eta_ms = int(trigger_at_ms)

        if eta_ms is None:
            window_ms = self._compute_event_window(event)
            return now, window_ms

        eta_ms = max(0, int(eta_ms) - swing_delay_ms)
        eta_ms -= int(self.config.reaction_offset_ms) + int(
            self.config.pre_press_offset_ms
        )
        eta_ms = max(0, eta_ms)

        window_ms = self._compute_event_window(event)
        execute_at = now + (eta_ms / 1000.0)
        return execute_at, window_ms

    def _compute_event_window(self, event: Dict[str, Any]) -> int:
        window_ms = event.get("window_ms")
        if window_ms is None or int(window_ms) <= 0:
            window_ms = self.config.default_window_ms

        barrel_width = event.get("barrel_width_px")
        if barrel_width:
            window_ms = max(
                window_ms,
                int(float(barrel_width) * self.config.barrel_window_ms_per_px),
            )

        shield_height = event.get("shield_height_px")
        if shield_height:
            window_ms = max(
                window_ms,
                int(float(shield_height) * self.config.shield_window_ms_per_px),
            )

        bat_height = event.get("bat_height_px")
        if bat_height:
            window_ms = max(
                window_ms,
                int(float(bat_height) * self.config.bat_window_ms_per_px),
            )

        return int(window_ms)

    def _infer_action_from_event(self, event: Dict[str, Any]) -> Optional[str]:
        event_type = event.get("type")
        if not isinstance(event_type, str):
            return None

        lowered = event_type.lower()
        if "shield" in lowered:
            action = self._infer_shield_action(event)
            if action:
                return action
        if "bat" in lowered:
            action = self._infer_bat_action(event)
            if action:
                return action

        if any(
            token in lowered
            for token in ("barrel", "arrow", "spear", "bottle", "spike", "stalactite")
        ):
            return "jump"
        if "fire_elf" in lowered or "elf" in lowered:
            return "attack_low"
        if "snake" in lowered:
            return "attack_low"
        if "pirate" in lowered and "sword" in lowered:
            return "attack_mid"
        if "roberto" in lowered:
            return "deflect"
        if any(
            token in lowered
            for token in ("gobbler", "ghoul", "zombie", "skeleton", "nose_goblin")
        ):
            return "attack_mid"

        mapped = self.config.event_action_map.get(event_type)
        if mapped:
            return mapped
        base = event_type.split("_", 1)[0]
        return self.config.event_action_map.get(base)

    def _event_center_y(self, event: Dict[str, Any]) -> Optional[float]:
        y = event.get("y")
        if y is None:
            return None
        try:
            y_val = float(y)
        except (TypeError, ValueError):
            return None
        height = event.get("height") or 0
        try:
            h_val = float(height)
        except (TypeError, ValueError):
            h_val = 0.0
        return y_val + (h_val / 2.0)

    def _event_frame_height(self, event: Dict[str, Any]) -> Optional[float]:
        frame_height = event.get("frame_height")
        if frame_height is None:
            frame_height = event.get("frame_height_px")
        if frame_height is None:
            return None
        try:
            value = float(frame_height)
        except (TypeError, ValueError):
            return None
        return value if value > 0 else None

    def _infer_shield_action(self, event: Dict[str, Any]) -> Optional[str]:
        center_y = self._event_center_y(event)
        frame_height = self._event_frame_height(event)
        if center_y is None or frame_height is None:
            return None
        ratio = center_y / frame_height
        return "attack_low" if ratio <= 0.5 else "attack_high"

    def _infer_bat_action(self, event: Dict[str, Any]) -> Optional[str]:
        center_y = self._event_center_y(event)
        frame_height = self._event_frame_height(event)
        if center_y is None or frame_height is None:
            return None
        ratio = center_y / frame_height
        if ratio <= 0.35:
            return "attack_high"
        if ratio <= 0.65:
            return "attack_mid"
        return "jump"

    async def _start_new_round(self) -> None:
        """Start a new round (retry)."""
        self.log("Starting new round...", "info")
        if self.adapter:
            await self.adapter.interact()
        await asyncio.sleep(1.0)
