"""
State parsing helpers for game automation.
"""

from typing import Dict, Any, List, Optional


def _coalesce(mapping: Dict[str, Any], *keys: str):
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "on"}
    return default


def _as_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(float(value.strip()))
        except ValueError:
            return default
    return default


def _as_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return default
    return default


def _direction_from_token(token: Any) -> Optional[str]:
    if not isinstance(token, str):
        return None
    token_lower = token.lower()
    for direction in ("up", "down", "left", "right"):
        if direction in token_lower:
            return direction
    return None


def _action_from_token(token: Any) -> Optional[str]:
    if not isinstance(token, str):
        return None
    token_lower = token.lower()
    if _direction_from_token(token_lower):
        return _direction_from_token(token_lower)
    if any(
        key in token_lower
        for key in (
            "attack_high",
            "high_attack",
            "high strike",
            "high_strike",
            "uppercut",
            "upper",
            "high",
        )
    ):
        return "attack_high"
    if any(
        key in token_lower
        for key in (
            "attack_mid",
            "mid_attack",
            "mid strike",
            "mid_strike",
            "middle",
            "mid",
            "center",
        )
    ):
        return "attack_mid"
    if any(
        key in token_lower
        for key in (
            "attack_low",
            "low_attack",
            "low strike",
            "low_strike",
            "lower",
            "duck",
            "low",
        )
    ):
        return "attack_low"
    action_aliases = {
        "slash": "slash",
        "strike": "slash",
        "attack": "slash",
        "hit": "slash",
        "thrust": "thrust",
        "stab": "thrust",
        "lunge": "thrust",
        "block": "block",
        "parry": "block",
        "defend": "block",
        "guard": "block",
        "deflect": "deflect",
        "dodge": "dodge",
        "jump": "jump",
    }
    for key, action in action_aliases.items():
        if key in token_lower:
            return action
    return None


def _event_type_from_token(token: Any) -> Optional[str]:
    if not isinstance(token, str):
        return None
    token_lower = token.lower()
    if "barrel" in token_lower:
        return "barrel_hop"
    if "arrow" in token_lower:
        return "arrow"
    if "spear" in token_lower:
        return "spear"
    if "bottle" in token_lower or "bomb" in token_lower:
        return "bottle"
    if "spike" in token_lower or "stalactite" in token_lower:
        return "spike"
    if "pirate" in token_lower and "sword" in token_lower:
        return "pirate_sword_raise"
    if "pirate" in token_lower:
        return "gobbler_pirate"
    if "gobbler" in token_lower:
        return "gobbler"
    if "fire elf" in token_lower or "fire_elf" in token_lower or "elf" in token_lower:
        return "fire_elf"
    if "snake" in token_lower:
        return "snake"
    if "nose" in token_lower and "shaman" in token_lower:
        return "nose_goblin_shaman"
    if "nose" in token_lower and "goblin" in token_lower:
        return "nose_goblin"
    if "ghoul" in token_lower:
        return "ghoul"
    if "zombie" in token_lower:
        return "ghoul"
    if "skeleton" in token_lower:
        return "bomber_skeleton"
    if "roberto" in token_lower:
        return "roberto"
    if "bat" in token_lower:
        return "bat"
    if "shield" in token_lower:
        return "shield"
    if "swing" in token_lower:
        return "swing"
    if "pirate" in token_lower and "sword" in token_lower:
        return "pirate_swing"
    if "arrow" in token_lower:
        return "arrow"
    if "spear" in token_lower:
        return "spear"
    if "bottle" in token_lower or "bomb" in token_lower:
        return "bottle"
    if "spike" in token_lower or "stalactite" in token_lower:
        return "spike"
    if "enemy" in token_lower:
        return "enemy_attack"
    if "hop" in token_lower:
        return "jump"
    return None


def _extract_minigame_state(raw_state: Dict[str, Any], *keys: str) -> Dict[str, Any]:
    for key in keys:
        candidate = raw_state.get(key)
        if isinstance(candidate, dict):
            return candidate
    minigames = raw_state.get("minigames") or raw_state.get("mini_games")
    if isinstance(minigames, dict):
        for key in keys:
            candidate = minigames.get(key)
            if isinstance(candidate, dict):
                return candidate
    return raw_state


def _extract_dance_state(raw_state: Dict[str, Any]) -> Dict[str, Any]:
    for key in ("dance", "pet_dance", "petdance"):
        candidate = raw_state.get(key)
        if isinstance(candidate, dict):
            return candidate
    minigames = raw_state.get("minigames") or raw_state.get("mini_games")
    if isinstance(minigames, dict):
        for key in ("dance", "pet_dance", "petdance"):
            candidate = minigames.get(key)
            if isinstance(candidate, dict):
                return candidate
    return raw_state


def _normalize_arrows(raw_arrows: Any) -> List[Dict[str, Any]]:
    normalized: List[Dict[str, Any]] = []
    if not isinstance(raw_arrows, list):
        return normalized
    for arrow in raw_arrows:
        if isinstance(arrow, str):
            direction = _direction_from_token(arrow)
            if direction:
                normalized.append(
                    {"direction": direction, "position": 0.0, "ready_to_press": True}
                )
            continue
        if isinstance(arrow, dict):
            direction = _coalesce(arrow, "direction", "dir", "key")
            direction = direction or _direction_from_token(
                _coalesce(arrow, "type", "label", "name")
            )
            if not direction:
                continue
            position = _as_float(
                _coalesce(arrow, "position", "pos", "y", "offset"), default=0.0
            )
            ready = _coalesce(arrow, "ready_to_press", "ready", "readyToPress")
            normalized.append(
                {
                    "direction": direction.lower(),
                    "position": position,
                    "ready_to_press": _as_bool(ready, default=True),
                }
            )
    return normalized


def _collect_arrow_tokens(
    state: Dict[str, Any], raw_state: Dict[str, Any]
) -> List[str]:
    tokens: List[str] = []
    for key in ("detected_elements", "detectedElements", "elements", "ui_elements"):
        items = state.get(key) or raw_state.get(key)
        if isinstance(items, list):
            tokens.extend([item for item in items if isinstance(item, str)])
    for key in ("audio_cues", "audioCues", "cues", "audio"):
        items = state.get(key) or raw_state.get(key)
        if isinstance(items, list):
            for cue in items:
                if isinstance(cue, str):
                    tokens.append(cue)
                elif isinstance(cue, dict):
                    cue_token = _coalesce(cue, "type", "name", "id")
                    if isinstance(cue_token, str):
                        tokens.append(cue_token)
    return tokens


def _collect_prompt_tokens(
    state: Dict[str, Any], raw_state: Dict[str, Any]
) -> List[str]:
    tokens: List[str] = []
    for key in ("detected_elements", "detectedElements", "elements", "ui_elements"):
        items = state.get(key) or raw_state.get(key)
        if isinstance(items, list):
            tokens.extend([item for item in items if isinstance(item, str)])
    for key in ("prompts", "prompt_tokens", "promptTokens", "actions"):
        items = state.get(key) or raw_state.get(key)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, str):
                    tokens.append(item)
                elif isinstance(item, dict):
                    token = _coalesce(item, "action", "prompt", "label", "name", "type")
                    if isinstance(token, str):
                        tokens.append(token)
    return tokens


def _normalize_prompts(raw_prompts: Any) -> List[Dict[str, Any]]:
    prompts: List[Dict[str, Any]] = []
    if isinstance(raw_prompts, dict):
        raw_list = [raw_prompts]
    elif isinstance(raw_prompts, str):
        raw_list = [raw_prompts]
    elif isinstance(raw_prompts, list):
        raw_list = raw_prompts
    else:
        return prompts

    for prompt in raw_list:
        if isinstance(prompt, str):
            action = _action_from_token(prompt)
            if action:
                prompts.append({"action": action, "raw": prompt, "ready": True})
            continue
        if isinstance(prompt, dict):
            action_token = _coalesce(
                prompt,
                "action",
                "prompt",
                "label",
                "name",
                "type",
                "direction",
            )
            action = _action_from_token(action_token)
            if not action:
                continue
            ready = _as_bool(
                _coalesce(prompt, "ready", "ready_to_press", "readyToPress"),
                default=True,
            )
            prompt_entry: Dict[str, Any] = {
                "action": action,
                "ready": ready,
            }
            prompt_id = _coalesce(prompt, "id", "prompt_id", "promptId", "sequence_id")
            if prompt_id is not None:
                prompt_entry["id"] = str(prompt_id)
            index = _coalesce(prompt, "index", "seq", "sequence", "order")
            if index is not None:
                prompt_entry["index"] = _as_int(index, default=0)
            due_in_ms = _coalesce(prompt, "due_in_ms", "dueInMs", "time_remaining_ms")
            if due_in_ms is not None:
                prompt_entry["due_in_ms"] = _as_int(due_in_ms, default=0)
            x_value = _coalesce(prompt, "x", "screen_x", "screenX")
            y_value = _coalesce(prompt, "y", "screen_y", "screenY")
            if x_value is not None:
                prompt_entry["x"] = _as_float(x_value, default=0.0)
            if y_value is not None:
                prompt_entry["y"] = _as_float(y_value, default=0.0)
            template = _coalesce(prompt, "template", "template_id", "templateId")
            if template is not None:
                prompt_entry["template"] = str(template)
            selector = _coalesce(prompt, "selector", "ui_selector", "uiSelector")
            if selector is not None:
                prompt_entry["selector"] = str(selector)
            prompts.append(prompt_entry)
    return prompts


def _normalize_timed_events(raw_events: Any) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    if raw_events is None:
        return events
    if isinstance(raw_events, dict):
        raw_list = [raw_events]
    elif isinstance(raw_events, str):
        raw_list = [raw_events]
    elif isinstance(raw_events, list):
        raw_list = raw_events
    else:
        return events

    for event in raw_list:
        if isinstance(event, str):
            action = _action_from_token(event)
            event_type = _event_type_from_token(event)
            if action or event_type:
                events.append(
                    {
                        "type": event_type,
                        "action": action,
                        "raw": event,
                    }
                )
            continue
        if not isinstance(event, dict):
            continue

        event_type = _coalesce(event, "type", "event", "kind", "name")
        if event_type is None:
            event_type = _event_type_from_token(
                _coalesce(event, "label", "prompt", "action")
            )
        event_type = str(event_type).lower() if event_type is not None else None

        action = _coalesce(event, "action", "prompt", "label", "name", "type")
        action = _action_from_token(action) or _action_from_token(event_type)

        eta_ms = _coalesce(
            event,
            "eta_ms",
            "time_to_hit_ms",
            "time_to_impact_ms",
            "time_to_trigger_ms",
            "delay_ms",
            "time_remaining_ms",
        )
        trigger_at_ms = _coalesce(
            event,
            "trigger_at_ms",
            "triggerAtMs",
            "deadline_ms",
            "deadlineMs",
            "due_at_ms",
        )
        window_ms = _coalesce(
            event,
            "window_ms",
            "windowMs",
            "hit_window_ms",
            "timing_window_ms",
            "timingWindowMs",
        )

        event_entry: Dict[str, Any] = {
            "type": event_type,
            "action": action,
        }

        event_id = _coalesce(event, "id", "event_id", "eventId", "uid")
        if event_id is not None:
            event_entry["id"] = str(event_id)

        priority = _coalesce(event, "priority", "prio", "weight")
        if priority is not None:
            event_entry["priority"] = _as_int(priority, default=0)

        target = _coalesce(event, "target", "enemy", "source", "attacker")
        if target is not None:
            event_entry["target"] = target

        if eta_ms is not None:
            event_entry["eta_ms"] = _as_int(eta_ms, default=0)
        if trigger_at_ms is not None:
            event_entry["trigger_at_ms"] = _as_int(trigger_at_ms, default=0)
        if window_ms is not None:
            event_entry["window_ms"] = _as_int(window_ms, default=0)

        for metric_key, aliases in {
            "barrel_width_px": ("barrel_width_px", "barrel_width", "width_px", "width"),
            "shield_height_px": (
                "shield_height_px",
                "shield_height",
                "height_px",
                "height",
            ),
            "bat_height_px": ("bat_height_px", "bat_height", "wing_height_px"),
            "swing_delay_ms": (
                "swing_delay_ms",
                "swing_delay",
                "delay_before_swing_ms",
            ),
        }.items():
            metric_value = _coalesce(event, *aliases)
            if metric_value is not None:
                event_entry[metric_key] = _as_int(metric_value, default=0)

        events.append(event_entry)

    return events


def parse_dance_state(raw_state: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(raw_state, dict):
        return {"arrows": [], "game_over": False, "success": False, "score": 0}

    dance_state = _extract_dance_state(raw_state)
    arrows = _normalize_arrows(_coalesce(dance_state, "arrows", "arrow_list"))

    if not arrows:
        tokens = _collect_arrow_tokens(dance_state, raw_state)
        for token in tokens:
            direction = _direction_from_token(token)
            if direction:
                arrows.append(
                    {"direction": direction, "position": 0.0, "ready_to_press": True}
                )

    game_over_value = _coalesce(
        dance_state,
        "game_over",
        "gameOver",
        "over",
        "finished",
        "complete",
        "completed",
        "done",
    )
    if game_over_value is None:
        game_over_value = _coalesce(raw_state, "game_over", "gameOver", "over")

    success_value = _coalesce(dance_state, "success", "won", "win", "result")
    if success_value is None:
        success_value = _coalesce(raw_state, "success", "won", "win", "result")

    score_value = _coalesce(dance_state, "score", "current_score", "points", "total")
    if score_value is None:
        score_value = _coalesce(raw_state, "score", "current_score", "points")

    can_retry_value = _coalesce(
        dance_state, "can_retry", "canRetry", "retry_available", "retryAvailable"
    )
    if can_retry_value is None:
        can_retry_value = _coalesce(raw_state, "can_retry", "retry_available")

    return {
        "arrows": arrows,
        "game_over": _as_bool(game_over_value, default=False),
        "success": _as_bool(success_value, default=False),
        "score": _as_int(score_value, default=0),
        "can_retry": _as_bool(can_retry_value, default=True),
    }


def parse_dueling_diego_state(raw_state: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(raw_state, dict):
        return {"prompts": [], "game_over": False, "success": False, "score": 0}

    diego_state = _extract_minigame_state(
        raw_state, "dueling_diego", "dueling", "diego", "dueling_diego_minigame"
    )

    prompts = _normalize_prompts(
        _coalesce(diego_state, "prompts", "sequence", "actions", "prompt")
    )
    events = _normalize_timed_events(
        _coalesce(
            diego_state,
            "events",
            "timed_events",
            "timedEvents",
            "hazards",
            "obstacles",
            "incoming",
            "attacks",
        )
    )
    if not prompts:
        tokens = _collect_prompt_tokens(diego_state, raw_state)
        for token in tokens:
            action = _action_from_token(token)
            if action:
                prompts.append({"action": action, "raw": token, "ready": True})
    if not events:
        tokens = _collect_prompt_tokens(diego_state, raw_state)
        for token in tokens:
            event_type = _event_type_from_token(token)
            action = _action_from_token(token)
            if event_type or action:
                events.append({"type": event_type, "action": action, "raw": token})

    game_over_value = _coalesce(
        diego_state,
        "game_over",
        "gameOver",
        "over",
        "finished",
        "complete",
        "completed",
        "done",
    )
    if game_over_value is None:
        game_over_value = _coalesce(raw_state, "game_over", "gameOver", "over")

    success_value = _coalesce(diego_state, "success", "won", "win", "result")
    if success_value is None:
        success_value = _coalesce(raw_state, "success", "won", "win", "result")

    score_value = _coalesce(diego_state, "score", "current_score", "points", "total")
    if score_value is None:
        score_value = _coalesce(raw_state, "score", "current_score", "points")

    timer_value = _coalesce(diego_state, "timer_ms", "timer", "time_remaining_ms")
    if timer_value is None:
        timer_value = _coalesce(raw_state, "timer_ms", "timer", "time_remaining_ms")

    ready_value = _coalesce(diego_state, "ready", "active", "in_game", "inGame")
    if ready_value is None:
        ready_value = _coalesce(raw_state, "ready", "active", "in_game", "inGame")

    now_ms = _coalesce(
        diego_state, "now_ms", "timestamp_ms", "time_ms", "frame_time_ms"
    )
    if now_ms is None:
        now_ms = _coalesce(
            raw_state, "now_ms", "timestamp_ms", "time_ms", "frame_time_ms"
        )

    return {
        "prompts": prompts,
        "events": events,
        "game_over": _as_bool(game_over_value, default=False),
        "success": _as_bool(success_value, default=False),
        "score": _as_int(score_value, default=0),
        "timer_ms": _as_int(timer_value, default=0),
        "ready": _as_bool(ready_value, default=True),
        "now_ms": _as_int(now_ms, default=0) if now_ms is not None else None,
    }
