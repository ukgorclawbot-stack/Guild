from __future__ import annotations

import os
import subprocess
from typing import Dict, Optional


WINDOW_MODE_ENV = "AAS_PROCESS_WINDOW_MODE"


def resolve_window_mode(value: Optional[str] = None) -> str:
    raw = (value or os.getenv(WINDOW_MODE_ENV, "inherit")).strip().lower()
    if raw in {"hidden", "hide", "headless", "no-window", "nowindow"}:
        return "hidden"
    if raw in {"detached", "detach", "background"}:
        return "detached"
    if raw in {"inherit", "unified", "attached", "console"}:
        return "inherit"
    return "inherit"


def build_subprocess_kwargs(
    *,
    detached: bool = True,
    window_mode: Optional[str] = None,
) -> Dict[str, object]:
    creationflags = 0
    start_new_session = False
    mode = resolve_window_mode(window_mode)

    if os.name == "nt":
        if detached or mode == "detached":
            creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        if mode == "hidden":
            creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
            creationflags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
        elif mode == "detached":
            creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
    else:
        if detached:
            start_new_session = True

    return {
        "creationflags": creationflags,
        "start_new_session": start_new_session,
    }
