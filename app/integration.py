import os
import time
from typing import Optional

import requests


BASE_URL = os.getenv("AAS_SMOKE_TEST_BASE_URL")


def _url(path: str) -> Optional[str]:
    if not BASE_URL:
        return None
    return f"{BASE_URL.rstrip('/')}/{path.lstrip('/')}"


def _get_with_retry(path: str, attempts: int = 3) -> Optional[requests.Response]:
    if not BASE_URL:
        return None
    response = None
    for _ in range(attempts):
        response = requests.get(_url(path), timeout=10)
        if response.status_code != 429:
            return response
        retry_after = response.headers.get("Retry-After")
        try:
            delay = int(retry_after) if retry_after else 5
        except ValueError:
            delay = 5
        time.sleep(min(delay, 900))
    return response


def integration_function_1() -> bool:
    response = _get_with_retry("status")
    return bool(response and response.status_code == 200)


def integration_function_2() -> bool:
    response = _get_with_retry(".well-known/aas-runtime")
    return bool(response and response.status_code == 200)


def integration_function_3() -> bool:
    response = _get_with_retry("batch/status")
    return bool(response and response.status_code == 200)
