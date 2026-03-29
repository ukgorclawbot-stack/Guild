import os
import time

import pytest
import requests

BASE_URL = os.getenv("AAS_SMOKE_TEST_BASE_URL")
pytestmark = pytest.mark.skipif(not BASE_URL, reason="AAS_SMOKE_TEST_BASE_URL not set")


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


def test_status_endpoint() -> None:
    response = _get_with_retry("status")
    assert response.status_code == 200


def test_runtime_snapshot_endpoint() -> None:
    response = _get_with_retry(".well-known/aas-runtime")
    assert response.status_code == 200


def test_batch_status_endpoint() -> None:
    response = _get_with_retry("batch/status")
    assert response.status_code in (200, 401)
