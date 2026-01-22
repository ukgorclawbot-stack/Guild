from __future__ import annotations

import os
import socket
import traceback
from typing import Any, Dict, Optional, Iterable

from loguru import logger

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None

_DEFAULT_API_URL = "https://api.honeybadger.io/v1/notices"
_HONEYBADGER_SINK_ID: Optional[int] = None
_HONEYBADGER_FILTER_KEY = "honeybadger_skip"


def _get_api_key() -> Optional[str]:
    return os.getenv("HONEYBADGER_API_KEY") or os.getenv("HONEYBADGER_PAT")


def honeybadger_configured() -> bool:
    return bool(_get_api_key())


def _format_backtrace(
    tb: Optional[Iterable[traceback.FrameSummary]],
) -> list[dict[str, Any]]:
    if not tb:
        return []
    frames = []
    for frame in tb:
        frames.append(
            {
                "file": frame.filename,
                "number": frame.lineno,
                "method": frame.name,
            }
        )
    return frames


def send_honeybadger_notice(
    message: str,
    *,
    class_name: str = "Error",
    context: Optional[Dict[str, Any]] = None,
    tags: Optional[list[str]] = None,
    backtrace: Optional[list[dict[str, Any]]] = None,
    timeout_s: float = 2.0,
) -> bool:
    api_key = _get_api_key()
    if not api_key:
        return False
    if requests is None:
        logger.bind(**{_HONEYBADGER_FILTER_KEY: True}).warning(
            "Honeybadger notice skipped: requests is unavailable"
        )
        return False

    payload: Dict[str, Any] = {
        "notifier": {
            "name": "AAS",
            "version": "1.0",
            "url": "https://github.com/aaroneous/AaroneousAutomationSuite",
        },
        "error": {
            "class": class_name,
            "message": message,
        },
        "server": {
            "hostname": socket.gethostname(),
        },
    }
    if context:
        payload["context"] = context
    if tags:
        payload["tags"] = tags
    if backtrace:
        payload["error"]["backtrace"] = backtrace

    try:
        response = requests.post(
            _DEFAULT_API_URL,
            headers={
                "X-API-Key": api_key,
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=timeout_s,
        )
        if 200 <= response.status_code < 300:
            return True
        logger.bind(**{_HONEYBADGER_FILTER_KEY: True}).warning(
            f"Honeybadger notice failed: {response.status_code} {response.text}"
        )
    except Exception as exc:
        logger.bind(**{_HONEYBADGER_FILTER_KEY: True}).warning(
            f"Honeybadger notice failed: {exc}"
        )
    return False


def notify_honeybadger_exception(
    exc: Exception,
    *,
    context: Optional[Dict[str, Any]] = None,
    tags: Optional[list[str]] = None,
    timeout_s: float = 2.0,
) -> bool:
    message = str(exc) or exc.__class__.__name__
    backtrace = _format_backtrace(traceback.extract_tb(exc.__traceback__))
    return send_honeybadger_notice(
        message,
        class_name=exc.__class__.__name__,
        context=context,
        tags=tags,
        backtrace=backtrace,
        timeout_s=timeout_s,
    )


def configure_honeybadger_logging(
    *,
    level: str = "ERROR",
    tags: Optional[list[str]] = None,
) -> bool:
    global _HONEYBADGER_SINK_ID
    if _HONEYBADGER_SINK_ID is not None:
        return True
    if os.getenv("HONEYBADGER_LOGGING_ENABLED", "true").lower() != "true":
        return False
    env_level = os.getenv("HONEYBADGER_LOG_LEVEL")
    if env_level:
        level = env_level.strip()
    if not honeybadger_configured():
        return False

    def _filter(record: Dict[str, Any]) -> bool:
        return not record.get("extra", {}).get(_HONEYBADGER_FILTER_KEY, False)

    def _sink(message) -> None:
        record = message.record
        exc = record.get("exception")
        context = {
            "logger": record.get("name"),
            "module": record.get("module"),
            "function": record.get("function"),
            "line": record.get("line"),
        }
        if exc and exc.value:
            notify_honeybadger_exception(
                exc.value,
                context=context,
                tags=tags,
            )
            return
        send_honeybadger_notice(
            record.get("message", "Unhandled error"),
            class_name=record.get("level").name if record.get("level") else "Error",
            context=context,
            tags=tags,
        )

    _HONEYBADGER_SINK_ID = logger.add(
        _sink,
        level=level,
        filter=_filter,
        enqueue=True,
        backtrace=False,
        diagnose=False,
    )
    return True
