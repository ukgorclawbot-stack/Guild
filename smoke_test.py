import logging
import os
import time

import pytest
import requests


BASE_URL = os.getenv("AAS_SMOKE_TEST_BASE_URL")
pytestmark = pytest.mark.skipif(
    not BASE_URL, reason="AAS_SMOKE_TEST_BASE_URL not set"
)


def _url(path: str) -> str:
    return f"{BASE_URL.rstrip('/')}/{path.lstrip('/')}"


def _get_with_retry(path: str, attempts: int = 3) -> requests.Response:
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


def log_test_result(test_name: str, result: bool) -> None:
    logging.info("%s: %s", test_name, "PASS" if result else "FAIL")


def test_api_connection() -> None:
    logging.basicConfig(level=logging.INFO)
    response = _get_with_retry("status")
    ok = response.status_code == 200
    log_test_result("test_api_connection", ok)
    assert ok


def test_runtime_snapshot() -> None:
    logging.basicConfig(level=logging.INFO)
    response = _get_with_retry(".well-known/aas-runtime")
    ok = response.status_code == 200
    log_test_result("test_runtime_snapshot", ok)
    assert ok
