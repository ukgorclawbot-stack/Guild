from __future__ import annotations

import json
import os
import socket
from datetime import datetime, timezone
from typing import Optional

from loguru import logger

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None


def datadog_configured() -> bool:
    return bool(os.getenv("DD_API_KEY"))


def _intake_url() -> str:
    explicit = os.getenv("DD_LOGS_INTAKE_URL")
    if explicit:
        return explicit
    site = os.getenv("DD_SITE", "datadoghq.com")
    return f"https://http-intake.logs.{site}/v1/input"


def send_datadog_log(
    message: str,
    *,
    level: str = "info",
    service: str = "aas-hub",
    tags: Optional[list[str]] = None,
    timeout_s: float = 2.0,
) -> bool:
    api_key = os.getenv("DD_API_KEY")
    if not api_key:
        return False
    if requests is None:
        logger.warning("Datadog log send skipped: requests is unavailable")
        return False

    payload = {
        "message": message,
        "ddsource": "aas",
        "service": service,
        "hostname": socket.gethostname(),
        "status": level,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if tags:
        payload["ddtags"] = ",".join(tags)

    try:
        response = requests.post(
            _intake_url(),
            headers={
                "DD-API-KEY": api_key,
                "Content-Type": "application/json",
            },
            data=json.dumps(payload),
            timeout=timeout_s,
        )
        if 200 <= response.status_code < 300:
            return True
        logger.warning(
            f"Datadog log send failed: {response.status_code} {response.text}"
        )
    except Exception as exc:
        logger.warning(f"Datadog log send failed: {exc}")
    return False
