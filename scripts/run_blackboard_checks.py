#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
VENV_PYTHON = PROJECT_ROOT / ".venv_blackboard" / "Scripts" / "python.exe"

TEST_ARGS = [
    "tests/test_blackboard_cli.py",
    "tests/test_coordination_blackboard_app_e2e.py",
    "tests/test_coordination_blackboard_routes.py",
    "tests/test_blackboard_orchestrator.py",
    "tests/test_local_repo_retriever.py",
    "tests/test_blackboard_hub_wiring.py",
    "tests/test_plugin_execution_policy.py",
    "tests/test_module_hive_registry.py",
    "tests/test_adapter_plugins.py",
    "tests/test_plugin_manifest_loading.py",
]


def _run(cmd: list[str]) -> int:
    proc = subprocess.run(cmd, cwd=PROJECT_ROOT, check=False)
    return int(proc.returncode)


def main() -> int:
    if not VENV_PYTHON.exists():
        print("[ERROR] Missing venv interpreter:", VENV_PYTHON)
        print("Create it with:")
        print("  python -m venv .venv_blackboard")
        print(
            "  .venv_blackboard\\Scripts\\python -m pip install --upgrade pip pytest fastapi starlette httpx pydantic-settings"
        )
        return 1

    compile_cmd = [
        str(VENV_PYTHON),
        "-m",
        "py_compile",
        "core/blackboard_orchestrator.py",
        "core/local_repo_retriever.py",
        "core/coordination/routes.py",
        "core/managers/hub.py",
        "scripts/blackboard_cli.py",
    ]
    if _run(compile_cmd) != 0:
        return 1

    pytest_cmd = [str(VENV_PYTHON), "-m", "pytest", *TEST_ARGS]
    return _run(pytest_cmd)


if __name__ == "__main__":
    raise SystemExit(main())
