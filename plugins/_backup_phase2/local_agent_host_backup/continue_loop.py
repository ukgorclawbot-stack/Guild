"""Reusable continue-until-terminal loop helpers for local agent orchestration."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable


OutcomeFetcher = Callable[[int], dict[str, Any]]
SoftBlockHandler = Callable[[int, dict[str, Any]], None]


@dataclass(frozen=True)
class ContinueLoopConfig:
    retry_budget: int = 3
    max_polls: int = 120
    poll_sec: float = 1.0
    auto_increment_attempts: bool = True


def run_until_terminal(
    fetch_outcome: OutcomeFetcher,
    *,
    attempts_used: int = 0,
    config: ContinueLoopConfig | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    on_soft_block: SoftBlockHandler | None = None,
) -> dict[str, Any]:
    """Run deterministic polling until terminal outcome or poll budget exhaustion."""

    cfg = config or ContinueLoopConfig()
    retry_budget = max(0, int(cfg.retry_budget))
    max_polls = max(1, int(cfg.max_polls))
    poll_sec = max(0.05, float(cfg.poll_sec))
    attempts = max(0, int(attempts_used))

    history: list[dict[str, Any]] = []
    last_payload: dict[str, Any] = {}
    max_polls_reached = False

    for poll in range(1, max_polls + 1):
        payload = fetch_outcome(attempts)
        last_payload = payload

        outcome = str(payload.get("outcome") or "").strip().lower() or "unknown"
        terminal = bool(payload.get("terminal"))

        history.append(
            {
                "poll": int(poll),
                "generatedUtc": datetime.now(timezone.utc).isoformat(),
                "outcome": outcome,
                "terminal": bool(terminal),
                "attemptsUsed": int(attempts),
            }
        )

        if outcome == "soft_block" and cfg.auto_increment_attempts:
            if on_soft_block is not None:
                try:
                    on_soft_block(attempts, payload)
                except Exception:
                    # Soft-block hooks are best-effort and must not break loop control.
                    pass
            if attempts < retry_budget:
                attempts += 1

        if terminal:
            break

        if poll < max_polls:
            sleep_fn(poll_sec)
    else:
        max_polls_reached = True

    return {
        "result": last_payload,
        "history": history,
        "loop": {
            "pollsExecuted": len(history),
            "maxPolls": int(max_polls),
            "maxPollsReached": bool(max_polls_reached),
            "attemptsUsedFinal": int(attempts),
            "retryBudget": int(retry_budget),
            "pollSec": float(poll_sec),
        },
    }
