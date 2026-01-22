#!/usr/bin/env python3
"""
Example: Multi-Window OpenCode with Labor Retry

This script demonstrates how to use the OpenCode adapter's multi-window mode
with automatic retry for labor-intensive tasks.

Use cases:
1. Parallel refactoring across multiple workspaces
2. Distributed code generation with fault tolerance
3. Multi-repo synchronization with retry on network failures
4. Testing across different environments simultaneously

Author: AAS Team
Date: 2026-01-13
"""

import json
import sys
import os
from pathlib import Path

# Add parent directory to path for imports
script_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(script_dir))

# Note: These imports are for demonstration purposes
# In actual usage, the adapter is invoked via CLI
try:
    from tools.opencode_adapter.opencode_adapter import retry_manager, RetryPolicy
    from tools.opencode_adapter.plugins.multi_window import WindowManager, WindowConfig

    imports_available = True
except ImportError as e:
    print(
        f"Note: Some imports not available ({e}). Examples will show CLI usage instead."
    )
    imports_available = False


def example_1_dual_window_refactor():
    """
    Example 1: Refactor code in two windows side-by-side

    Use case: Compare before/after during refactoring
    """
    print("\n=== Example 1: Dual Window Refactor ===\n")

    contract = {
        "schemaName": "MultiWindowOrchestration",
        "schemaVersion": "1.0.0",
        "session_id": "dual-refactor-session",
        "windows": [
            {
                "window_id": "before",
                "editor_path": "code",
                "workspace_path": ".",
                "position": [0, 0],
                "size": [960, 1080],
                "extensions": ["github.copilot"],
                "contract_path": "contracts/examples/refactor-before.json",
            },
            {
                "window_id": "after",
                "editor_path": "code",
                "workspace_path": ".",
                "position": [960, 0],
                "size": [960, 1080],
                "extensions": ["github.copilot"],
                "contract_path": "contracts/examples/refactor-after.json",
            },
        ],
        "mode": "parallel",
        "retry_policy": {
            "max_retries": 3,
            "initial_delay": 2.0,
            "backoff_multiplier": 2.0,
            "jitter": True,
        },
    }

    # Save contract
    contract_path = "artifacts/examples/dual_refactor.json"
    os.makedirs(os.path.dirname(contract_path), exist_ok=True)
    with open(contract_path, "w") as f:
        json.dump(contract, f, indent=2)

    print(f"Contract saved to: {contract_path}")
    print("\nTo execute:")
    print(
        f"  python tools/opencode_adapter/opencode_adapter.py {contract_path} --retry --log dual_refactor.log"
    )
    print()


def example_2_multi_repo_sync():
    """
    Example 2: Synchronize changes across multiple repositories

    Use case: Apply a security patch to multiple projects with retry
    """
    print("\n=== Example 2: Multi-Repo Sync with Retry ===\n")

    repos = ["/path/to/repo1", "/path/to/repo2", "/path/to/repo3"]

    windows = []
    for i, repo in enumerate(repos):
        windows.append(
            {
                "window_id": f"repo-{i+1}",
                "editor_path": "code",
                "workspace_path": repo,
                "position": [i * 640, 0],
                "size": [640, 1080],
                "extensions": ["github.copilot"],
                "contract_path": f"contracts/sync-tasks/repo-{i+1}.json",
            }
        )

    contract = {
        "schemaName": "MultiWindowOrchestration",
        "schemaVersion": "1.0.0",
        "session_id": "multi-repo-sync",
        "windows": windows,
        "mode": "parallel",
        "retry_policy": {
            "max_retries": 5,
            "initial_delay": 3.0,
            "backoff_multiplier": 2.5,
            "max_delay": 60.0,
        },
        "on_failure": "retry_failed",
        "notification": {
            "method": "console",
            "events": ["session_start", "session_complete", "window_fail"],
        },
    }

    contract_path = "artifacts/examples/multi_repo_sync.json"
    os.makedirs(os.path.dirname(contract_path), exist_ok=True)
    with open(contract_path, "w") as f:
        json.dump(contract, f, indent=2)

    print(f"Contract saved to: {contract_path}")
    print("\nTo execute:")
    print(
        f"  python tools/opencode_adapter/opencode_adapter.py {contract_path} --retry --max-retries 5 --log sync.log"
    )
    print()


def example_3_recovery_from_failure():
    """
    Example 3: Recover a failed task from saved state

    Use case: System crashed mid-task, resume from checkpoint
    """
    print("\n=== Example 3: Task Recovery ===\n")

    print("Scenario: A long-running task failed after 2 hours")
    print("Solution: Use --recover to resume from saved state\n")

    print("1. Original task fails:")
    print("   $ python tools/opencode_adapter/opencode_adapter.py task.json --retry")
    print("   [retry] Task task-123 failed on attempt 2")
    print("   [retry] State saved to artifacts/retry_states/task-123.json\n")

    print("2. Recover the task:")
    print(
        "   $ python tools/opencode_adapter/opencode_adapter.py --recover task-123 --log recovery.log"
    )
    print("   [Recovery] Attempting to recover task: task-123")
    print("   [Recovery] Task task-123 recovered successfully\n")


def example_4_programmatic_usage():
    """
    Example 4: Use WindowManager and RetryManager programmatically

    Use case: Custom orchestration logic in Python
    """
    print("\n=== Example 4: Programmatic Usage ===\n")

    if not imports_available:
        print("Note: This example requires the adapter modules to be importable.")
        print("Run from the AAS root directory or install the package.\n")
        print("Example code:")
        print(
            """
from tools.opencode_adapter.plugins.multi_window import WindowManager, WindowConfig

# Create window configurations
window_configs = [
    WindowConfig(
        window_id="dev-env",
        editor_path="code",
        workspace_path=".",
        position=(0, 0),
        size=(1920, 1080),
        extensions=["github.copilot", "ms-python.python"]
    )
]

# Create session
manager = WindowManager()
session = manager.create_session("dev-session", window_configs)
print(f"Created session: {session.session_id}")

# Spawn windows
results = manager.spawn_all()
for window_id, success in results.items():
    print(f"Window {window_id}: {'spawned' if success else 'failed'}")
"""
        )
        return

    # Create window configurations
    window_configs = [
        WindowConfig(
            window_id="dev-env",
            editor_path="code",
            workspace_path=".",
            position=(0, 0),
            size=(1920, 1080),
            extensions=["github.copilot", "ms-python.python"],
        )
    ]

    # Create session
    manager = WindowManager()
    session = manager.create_session("dev-session", window_configs)

    print(f"Created session: {session.session_id}")
    print(f"Session file: artifacts/opencode_sessions/{session.session_id}.json")

    # Spawn windows
    print("\nSpawning windows...")
    results = manager.spawn_all()

    for window_id, success in results.items():
        status = "[OK]" if success else "[FAIL]"
        print(f"  {status} Window {window_id}: {'spawned' if success else 'failed'}")

    print("\nTo close all windows:")
    print("  manager.close_all()")
    print()


def example_5_sequential_pipeline():
    """
    Example 5: Sequential pipeline with retry per stage

    Use case: Multi-stage code generation where each stage depends on previous
    """
    print("\n=== Example 5: Sequential Pipeline ===\n")

    stages = ["design", "implement", "test", "document"]

    windows = []
    for i, stage in enumerate(stages):
        windows.append(
            {
                "window_id": f"stage-{stage}",
                "editor_path": "code",
                "workspace_path": ".",
                "position": [0, i * 270],
                "size": [1920, 250],
                "extensions": ["github.copilot"],
                "contract_path": f"contracts/pipeline/{stage}.json",
            }
        )

    contract = {
        "schemaName": "MultiWindowOrchestration",
        "schemaVersion": "1.0.0",
        "session_id": "sequential-pipeline",
        "windows": windows,
        "mode": "sequential",  # Run one after another
        "retry_policy": {
            "max_retries": 3,
            "initial_delay": 1.0,
            "backoff_multiplier": 2.0,
        },
        "coordination": {
            "shared_state_path": "artifacts/pipeline_state.json",
            "wait_for_completion": True,
        },
        "on_failure": "abort_all",  # Stop pipeline if any stage fails
    }

    contract_path = "artifacts/examples/sequential_pipeline.json"
    os.makedirs(os.path.dirname(contract_path), exist_ok=True)
    with open(contract_path, "w") as f:
        json.dump(contract, f, indent=2)

    print(f"Contract saved to: {contract_path}")
    print("\nPipeline stages:")
    for i, stage in enumerate(stages, 1):
        print(f"  {i}. {stage.capitalize()}")

    print("\nTo execute:")
    print(
        f"  python tools/opencode_adapter/opencode_adapter.py {contract_path} --retry --log pipeline.log"
    )
    print()


def main():
    """Run all examples"""
    print("=" * 60)
    print("OpenCode Multi-Window with Labor Retry - Examples")
    print("=" * 60)

    example_1_dual_window_refactor()
    example_2_multi_repo_sync()
    example_3_recovery_from_failure()
    example_4_programmatic_usage()
    example_5_sequential_pipeline()

    print("\n" + "=" * 60)
    print("For more information, see:")
    print("  - tools/opencode_adapter/README.md")
    print("  - contracts/schema/multi-window-orchestration.v1.schema.json")
    print("=" * 60)
    print()


if __name__ == "__main__":
    main()
