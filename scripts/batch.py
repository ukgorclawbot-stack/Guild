"""
Unified batch operations CLI.

Replaces scattered batch helper scripts with a single interface.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
import click

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.managers import ManagerHub  # noqa: E402


def get_hub() -> ManagerHub:
    return ManagerHub.create()


@click.group()
def cli():
    """Batch operations (submit, status, task)."""
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")


@cli.command()
@click.option(
    "--max", "max_tasks", default=50, show_default=True, help="Maximum tasks to batch"
)
def submit(max_tasks: int):
    """Submit eligible tasks to batch (aggressive by default)."""
    hub = get_hub()
    if not hub.unified_batch:
        click.echo("Batch API not configured; set OPENAI_API_KEY and retry.")
        raise SystemExit(1)

    tasks = hub.tasks.find_unbatched_tasks(max_tasks)
    if not tasks:
        click.echo("No eligible tasks to batch.")
        return

    submission = asyncio.run(
        hub.unified_batch.create_batch(
            tasks=tasks,
            description=f"CLI submit: {len(tasks)} tasks",
            intelligent=True,
        )
    )
    batch_id = None
    submitted = submission.get("submitted_batches", []) if isinstance(submission, dict) else []
    if submitted and isinstance(submitted[0], dict):
        batch_id = submitted[0].get("batch_id")
    if not batch_id and isinstance(submission, dict):
        batch_id = submission.get("batch_id")

    if batch_id:
        click.echo(f"✓ Batch submitted: {batch_id}")
    else:
        click.echo("Batch submission returned no batch id.")


@cli.command()
def status():
    """List active batches."""
    hub = get_hub()
    if not hub.unified_batch:
        click.echo("Batch API not configured; set OPENAI_API_KEY and retry.")
        raise SystemExit(1)
    runs = hub.unified_batch.list_runs()
    if not runs:
        click.echo("No active batches.")
        return
    for run in runs:
        click.echo(
            f"{run.get('provider_batch_id')} | {run.get('status')} | "
            f"tasks={run.get('task_count')} | desc={run.get('description')}"
        )


@cli.command()
@click.argument("batch_id")
def check(batch_id: str):
    """Check a specific batch."""
    hub = get_hub()
    if not hub.unified_batch:
        click.echo("Batch API not configured; set OPENAI_API_KEY and retry.")
        raise SystemExit(1)
    try:
        status = asyncio.run(hub.unified_batch.monitor_batch(batch_id))
        click.echo(f"{batch_id}: {status}")
    except Exception as e:
        click.echo(f"Error: {e}")
        raise SystemExit(1)


@cli.command()
@click.argument("task_id")
def task(task_id: str):
    """Batch a single task."""
    hub = get_hub()
    if not hub.unified_batch:
        click.echo("Batch API not configured; set OPENAI_API_KEY and retry.")
        raise SystemExit(1)
    task = hub.tasks.get_task_status(task_id)
    if "error" in task:
        click.echo(f"Failed to load task {task_id}")
        raise SystemExit(1)

    submission = asyncio.run(
        hub.unified_batch.create_batch(
            tasks=[{**task, "id": task_id}],
            description=f"CLI single task: {task_id}",
            intelligent=True,
        )
    )
    batch_id = None
    submitted = submission.get("submitted_batches", []) if isinstance(submission, dict) else []
    if submitted and isinstance(submitted[0], dict):
        batch_id = submitted[0].get("batch_id")
    if not batch_id and isinstance(submission, dict):
        batch_id = submission.get("batch_id")

    if batch_id:
        click.echo(f"✓ Task {task_id} batched ({batch_id})")
    else:
        click.echo(f"Failed to batch task {task_id}")


if __name__ == "__main__":
    cli()
