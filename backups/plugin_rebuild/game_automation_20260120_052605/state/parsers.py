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


def _collect_arrow_tokens(state: Dict[str, Any], raw_state: Dict[str, Any]) -> List[str]:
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

    score_value = _coalesce(
        dance_state, "score", "current_score", "points", "total"
    )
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
