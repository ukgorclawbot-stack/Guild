from __future__ import annotations

import os
import subprocess
from typing import Optional, Tuple


def _get_login() -> Optional[str]:
    return os.getenv("docker_login") or os.getenv("DOCKER_LOGIN")


def _get_token() -> Optional[str]:
    return os.getenv("DOCKER_PAT")


def docker_configured() -> bool:
    return bool(_get_login() and _get_token())


def docker_login(registry: Optional[str] = None) -> Tuple[bool, str]:
    username = _get_login()
    token = _get_token()
    if not username or not token:
        return False, "Missing DOCKER_PAT or docker_login"

    cmd = ["docker", "login", "--username", username, "--password-stdin"]
    if registry:
        cmd.append(registry)

    try:
        result = subprocess.run(
            cmd,
            input=token.encode("utf-8"),
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return False, "docker CLI not found"
    except Exception as exc:
        return False, f"docker login failed: {exc}"

    output = (result.stderr or result.stdout).decode("utf-8", errors="ignore").strip()
    if result.returncode == 0:
        return True, output or "docker login succeeded"
    return False, output or f"docker login failed (code {result.returncode})"
