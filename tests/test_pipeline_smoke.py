import os

import pytest

from app.integration import (
    integration_function_1,
    integration_function_2,
    integration_function_3,
)


BASE_URL = os.getenv("AAS_SMOKE_TEST_BASE_URL")
pytestmark = pytest.mark.skipif(
    not BASE_URL, reason="AAS_SMOKE_TEST_BASE_URL not set"
)


def test_pipeline_smoke_status() -> None:
    assert integration_function_1()


def test_pipeline_smoke_runtime() -> None:
    assert integration_function_2()


def test_pipeline_smoke_batch_status() -> None:
    assert integration_function_3()
