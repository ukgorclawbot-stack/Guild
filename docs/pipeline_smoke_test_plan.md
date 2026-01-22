# Pipeline Smoke Test Plan

## Purpose
Define a lightweight smoke test process for the pipeline integration flow.

## Environment Setup
- Ensure the target environment is reachable and stable.
- Example command to provision a test environment:
  - `./create_env.sh --name="pipeline-test" --base_env="staging"`
- Export the base URL for smoke tests:
  - `export AAS_SMOKE_TEST_BASE_URL="http://127.0.0.1:8000"`

## Smoke Test Criteria
- Status endpoint responds with HTTP 200.
- Runtime endpoint (`/.well-known/aas-runtime`) responds with HTTP 200.
- Logs show no critical errors during the test window.

## Execution Steps
1. Confirm the test environment is up and reachable.
2. Run the smoke tests:
   - `pytest smoke_test.py`
3. Capture stdout/stderr logs for the run.

## Result Reporting
- Record the test date, environment, and base URL.
- Summarize pass/fail for each test.
- Attach logs or references to log files.

## Failure Analysis
- Identify the failing test case and endpoint.
- Capture response status/body where available.
- Document root cause and remediation notes.
