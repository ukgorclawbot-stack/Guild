"""
AAS Unified CLI - Modern command-line interface with grouped commands

This is a prototype for the improved CLI structure using Click.
Gradually migrates functionality from task_manager_cli.py with better UX.

Usage:
    python scripts/aas_cli.py task list --status=queued
    python scripts/aas_cli.py task claim AAS-123
    python scripts/aas_cli.py batch status <batch_id>
    python scripts/aas_cli.py workspace scan
    python scripts/aas_cli.py agent roster
    python scripts/aas_cli.py agent help-request AAS-123 <session-id>
    python scripts/aas_cli.py local-agent status
    python scripts/aas_cli.py local-agent start --tunnel-provider tailscale --tunnel-funnel
    python scripts/aas_cli.py setup
"""

import asyncio
import json
import os
import sys
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from pathlib import Path
import signal
import socket
import subprocess
import platform
from typing import Optional, List, Any, cast

try:
    from dotenv import load_dotenv as _load_dotenv
except Exception:
    _load_dotenv = None


def load_dotenv(*args, **kwargs) -> bool:
    if _load_dotenv is None:
        return False
    return bool(_load_dotenv(*args, **kwargs))


# Ensure UTF-8 output to avoid Windows charmap errors.
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
try:
    stdout_reconfigure = getattr(cast(Any, sys.stdout), "reconfigure", None)
    if callable(stdout_reconfigure):
        stdout_reconfigure(encoding="utf-8")
    stderr_reconfigure = getattr(cast(Any, sys.stderr), "reconfigure", None)
    if callable(stderr_reconfigure):
        stderr_reconfigure(encoding="utf-8")
except (AttributeError, OSError, ValueError):
    pass

sys.path.insert(0, str(Path(__file__).parent.parent))

import click
from loguru import logger
from datetime import datetime

# Import after path setup
try:
    from core.config import find_workspace_env as _find_workspace_env
except Exception:
    _find_workspace_env = None

try:
    from core.managers import ManagerHub as _ManagerHub
except Exception as exc:
    _ManagerHub = None
    _managerhub_error = exc
else:
    _managerhub_error = None


def find_workspace_env(start: Optional[Path] = None) -> Optional[Path]:
    if _find_workspace_env is None:
        return None
    try:
        return _find_workspace_env(start)
    except Exception:
        return None


PROJECT_ROOT = Path(__file__).parent.parent
PID_FILE = PROJECT_ROOT / "artifacts" / "hub.pid"


def _env_truthy(value: Optional[str]) -> bool:
    if value is None:
        return False
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _load_env_lines(path: Path) -> List[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def _set_env_kv(lines: List[str], key: str, value: str) -> List[str]:
    pattern = re.compile(rf"^\s*(export\s+)?{re.escape(key)}\s*=")
    for idx, line in enumerate(lines):
        if pattern.match(line) and not line.lstrip().startswith("#"):
            prefix = "export " if line.lstrip().startswith("export ") else ""
            lines[idx] = f"{prefix}{key}={value}"
            return lines
    lines.append(f"{key}={value}")
    return lines


def _get_env_value(lines: List[str], key: str) -> Optional[str]:
    pattern = re.compile(rf"^\s*(export\s+)?{re.escape(key)}\s*=\s*(.*)\s*$")
    for line in lines:
        if line.lstrip().startswith("#"):
            continue
        match = pattern.match(line)
        if match:
            return match.group(2)
    return None


def _check_url_reachable(url: str, timeout: float = 0.5) -> bool:
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port
        if not host:
            return False
        if port is None:
            port = 443 if parsed.scheme == "https" else 80
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def _http_status(url: str, timeout: float = 1.0) -> Optional[int]:
    try:
        req = Request(url, method="GET")
        with urlopen(req, timeout=timeout) as resp:
            return getattr(resp, "status", None) or 200
    except HTTPError as exc:
        return exc.code
    except URLError:
        return None
    except Exception:
        return None


def _read_pid() -> Optional[int]:
    try:
        if PID_FILE.exists():
            return int(PID_FILE.read_text(encoding="utf-8").strip())
    except Exception:
        return None
    return None


def _is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _create_cli_hub():
    if _ManagerHub is None:
        raise RuntimeError(f"ManagerHub unavailable: {_managerhub_error}")
    try:
        return _ManagerHub.create()
    except Exception:
        if not os.getenv("OPENAI_API_KEY"):
            os.environ["OPENAI_API_KEY"] = "sk-dummy-key-for-cli-operations"
        return _ManagerHub.create()


TASK_ID_RE = re.compile(r"^AAS-\d{3,}$", re.IGNORECASE)
QUEST_ID_RE = re.compile(r"^Q-\d{3,}$", re.IGNORECASE)


def _normalize_task_status(value: str) -> str:
    if not value:
        return ""
    normalized = value.strip().lower().replace("_", " ").replace("-", " ")
    return " ".join(normalized.split())


def _normalize_priority(value: str) -> str:
    if not value:
        return ""
    return value.strip().lower()


class TaskIdParamType(click.ParamType):
    name = "task-id"

    def convert(self, value, param, ctx):
        if value is None:
            return value
        if not TASK_ID_RE.match(value):
            self.fail("Task ID must look like AAS-123", param, ctx)
        return value.upper()


class QuestIdParamType(click.ParamType):
    name = "quest-id"

    def convert(self, value, param, ctx):
        if value is None:
            return value
        if not QUEST_ID_RE.match(value):
            self.fail("Quest ID must look like Q-001", param, ctx)
        return value.upper()


class TaskStatusParamType(click.ParamType):
    name = "task-status"

    def convert(self, value, param, ctx):
        if value is None:
            return value
        normalized = _normalize_task_status(value)
        alias_map = {
            "queued": "queued",
            "in progress": "in progress",
            "inprogress": "in progress",
            "done": "done",
            "completed": "done",
            "blocked": "blocked",
        }
        if normalized not in alias_map:
            self.fail(
                "Status must be queued, in-progress, done, or blocked", param, ctx
            )
        return alias_map[normalized]


class TaskPriorityParamType(click.ParamType):
    name = "task-priority"

    def convert(self, value, param, ctx):
        if value is None:
            return value
        normalized = _normalize_priority(value)
        allowed = {"urgent", "high", "medium", "low"}
        if normalized not in allowed:
            self.fail("Priority must be urgent, high, medium, or low", param, ctx)
        return normalized


@click.group()
@click.option("--debug", is_flag=True, help="Enable debug logging")
@click.option(
    "--config-file", type=click.Path(exists=True), help="Custom config file path"
)
@click.pass_context
def cli(ctx, debug, config_file):
    """
    🚀 AAS Unified CLI - Manage tasks, batches, and workspace health

    Examples:
        aas task list                    # List all tasks
        aas task claim                   # Auto-claim next task
        aas batch submit AAS-123         # Submit task to batch
        aas workspace scan               # Scan workspace health
        aas health                       # Overall system health
    """
    ctx.ensure_object(dict)
    ctx.obj["DEBUG"] = debug
    ctx.obj["hub"] = None

    # Skip heavy init for lightweight commands
    lazy_commands = {
        "achievements",
        "start",
        "stop",
        "status",
        "doctor",
        "setup",
        "launch",
        "docs-generate",
        "devtoys",
        "ngrok",
        "docker",
        "datadog",
        "mcp",
        "local-agent",
        "plugin",
        "approvals",
        "research",
        "deps",
        "opencode",
    }
    if ctx.invoked_subcommand in lazy_commands:
        return

    if _ManagerHub is None:
        click.echo(f"❌ ManagerHub import failed: {_managerhub_error}", err=True)
        sys.exit(1)

    # Configure logging
    if debug:
        logger.remove()
        logger.add(sys.stderr, level="DEBUG")

    # Initialize hub
    try:
        ctx.obj["hub"] = _ManagerHub.create()
        if debug:
            logger.debug("ManagerHub initialized successfully")
    except Exception as e:
        click.echo(f"❌ Failed to initialize ManagerHub: {e}", err=True)
        if debug:
            raise
        sys.exit(1)


# ============================================================================
# Hub lifecycle (start/stop/status) + doctor
# ============================================================================


@cli.command()
@click.option("--inline-tray", is_flag=True, help="Run Hub and tray in one process")
def start(inline_tray):
    """Start the Hub (detached)."""
    existing = _read_pid()
    if existing and _is_running(existing):
        click.echo(f"Hub already running (pid {existing}).")
        return
    env = os.environ.copy()
    env.setdefault("AAS_LAUNCHED_VIA_TRAY", "1")
    if inline_tray:
        env["AAS_INLINE_TRAY"] = "1"
    try:
        proc = subprocess.Popen(
            [sys.executable, "hub.py"],
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,  # avoid tying to terminal session
        )
        click.echo(f"Hub starting (pid {proc.pid}).")
    except Exception as e:
        click.echo(f"Failed to start Hub: {e}", err=True)
        raise SystemExit(1)


@cli.command()
@click.option(
    "--no-clean-temp", is_flag=True, help="Skip temp file cleanup during prep"
)
@click.option(
    "--no-kill-zombies", is_flag=True, help="Skip killing listeners on 50051/8000"
)
@click.option("--wait", is_flag=True, help="Wait for web server readiness after launch")
@click.option("--no-wait", is_flag=True, help="Skip waiting for readiness after launch")
@click.option(
    "--wait-timeout",
    default=15.0,
    show_default=True,
    help="Seconds to wait when --wait is set",
)
@click.option(
    "--log-max-mb",
    default=100,
    show_default=True,
    help="Rotate hub.log above this size",
)
@click.option("--inline-tray", is_flag=True, help="Start tray inline if available")
@click.option("--instance", default=None, help="Instance id for multi-hub runs")
@click.option("--web-host", default=None, help="Web host override for hub")
@click.option("--web-port", type=int, default=None, help="Web port override for hub")
@click.option("--ipc-port", type=int, default=None, help="IPC port override for hub")
@click.option("--report-only", is_flag=True, help="Run preflight checks only")
@click.option("--attach", is_flag=True, help="Attach to active hub if available")
@click.option(
    "--single-instance",
    is_flag=True,
    help="Respect active hub and avoid launching a new instance",
)
@click.option(
    "--startup-profile",
    type=click.Choice(["full", "hub-only", "headless"], case_sensitive=False),
    default=None,
    help="Startup profile for extra runtimes",
)
@click.option("--no-merlin", is_flag=True, help="Skip starting Merlin")
@click.option("--no-tray", is_flag=True, help="Skip starting tray app")
@click.option("--no-dashboard", is_flag=True, help="Skip opening Mission Control")
@click.option("--no-local-agent", is_flag=True, help="Skip starting local agent")
@click.option("--skip-deps", is_flag=True, help="Skip dependency validation/install")
@click.option("--force-deps", is_flag=True, help="Force dependency install")
def launch(
    no_clean_temp,
    no_kill_zombies,
    wait,
    no_wait,
    wait_timeout,
    log_max_mb,
    inline_tray,
    instance,
    web_host,
    web_port,
    ipc_port,
    report_only,
    attach,
    single_instance,
    startup_profile,
    no_merlin,
    no_tray,
    no_dashboard,
    no_local_agent,
    skip_deps,
    force_deps,
):
    """Prep workspace, run preflight, and start the Hub (orchestrator)."""
    args = ["launch"]
    if no_clean_temp:
        args.append("--no-clean-temp")
    if no_kill_zombies:
        args.append("--no-kill-zombies")
    if wait and not no_wait:
        args.append("--wait")
    if no_wait or not wait:
        args.append("--no-wait")
    args.extend(["--wait-timeout", str(wait_timeout)])
    if log_max_mb is not None:
        args.extend(["--log-max-mb", str(log_max_mb)])
    if inline_tray:
        args.append("--inline-tray")
    if instance:
        args.extend(["--instance", instance])
    if web_host:
        args.extend(["--web-host", web_host])
    if web_port:
        args.extend(["--web-port", str(web_port)])
    if ipc_port:
        args.extend(["--ipc-port", str(ipc_port)])
    if report_only:
        args.append("--report-only")
    if attach:
        args.append("--attach")
    if single_instance:
        args.append("--single-instance")
    if startup_profile:
        args.extend(["--startup-profile", startup_profile])
    if no_merlin:
        args.append("--no-merlin")
    if no_tray:
        args.append("--no-tray")
    if no_dashboard:
        args.append("--no-dashboard")
    if no_local_agent:
        args.append("--no-local-agent")
    if skip_deps:
        args.append("--skip-deps")
    if force_deps:
        args.append("--force-deps")

    try:
        subprocess.check_call([sys.executable, "scripts/aas_orchestrator.py", *args])
    except subprocess.CalledProcessError as e:
        click.echo(f"❌ Orchestrator failed: {e}", err=True)
        raise SystemExit(1)


@cli.command()
def stop():
    """Stop the Hub using the recorded PID."""
    pid = _read_pid()
    if not pid:
        click.echo("No PID file found (Hub may not be running).")
        return
    if not _is_running(pid):
        click.echo("PID file found but process is not running; cleaning up PID file.")
        PID_FILE.unlink(missing_ok=True)
        return
    try:
        os.kill(pid, signal.SIGTERM)
        click.echo(f"Sent SIGTERM to Hub (pid {pid}).")
    except Exception as e:
        click.echo(f"Failed to stop Hub: {e}", err=True)
        raise SystemExit(1)


@cli.command()
def status():
    """Show Hub running status."""
    pid = _read_pid()
    if pid and _is_running(pid):
        click.echo(f"Hub running (pid {pid}).")
    else:
        click.echo("Hub not running.")


@cli.command("savings-report")
@click.option(
    "--component",
    "components",
    multiple=True,
    help="Limit report to specific component ids (repeatable)",
)
@click.option(
    "--output",
    default=None,
    help="Write report to a file (defaults to artifacts/optimization/savings_report.json)",
)
@click.option("--json", "output_json", is_flag=True, help="Print JSON to stdout")
def savings_report(components, output, output_json):
    """Generate optimization savings report."""
    from core.optimization.savings_report import OptimizationSavingsReporter

    reporter = (
        OptimizationSavingsReporter(output_path=output)
        if output
        else OptimizationSavingsReporter()
    )
    report = reporter.build_report(list(components) or None)

    saved_path = None
    if output:
        saved_path = reporter.save_report(report)

    if output_json or not saved_path:
        click.echo(json.dumps(report, indent=2))
        return
    click.echo(f"Saved report to {saved_path}")


@cli.command()
@click.option("--check-hub", is_flag=True, help="Probe Hub HTTP endpoints if running")
def doctor(check_hub: bool):
    """Quick environment and dependency check."""
    env_path = find_workspace_env(PROJECT_ROOT)
    if env_path:
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)
    checks = []

    def add(label: str, ok: bool, detail: str = ""):
        checks.append((label, ok, detail))

    add("Python >=3.12", sys.version_info >= (3, 12), platform.python_version())
    add(
        ".env present",
        env_path is not None and env_path.exists(),
        str(env_path) if env_path else "not found",
    )
    openai_key = os.getenv("OPENAI_API_KEY")
    prefer_local = _env_truthy(os.getenv("AAS_PREFER_LOCAL_LLM"))

    add(
        "OPENAI_API_KEY set",
        bool(openai_key),
        "missing" if not openai_key else "set",
    )
    add(
        "Prefer local LLM",
        prefer_local,
        "AAS_PREFER_LOCAL_LLM=1" if prefer_local else "disabled",
    )

    try:
        import importlib

        importlib.import_module("sqlite_vec")
        add("sqlite-vec", True, "installed")
    except Exception as e:
        add("sqlite-vec", False, str(e))

    for port in (50051, 8000):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                add(f"Port {port}", True, "available")
            except OSError as e:
                add(f"Port {port}", False, f"in use ({e})")

    if prefer_local:
        ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
        lmstudio_url = os.getenv("LM_STUDIO_URL", "http://localhost:1234")
        add("OLLAMA_URL", bool(ollama_url), ollama_url)
        add("LM_STUDIO_URL", bool(lmstudio_url), lmstudio_url)
        add("Ollama reachable", _check_url_reachable(ollama_url), "connect")
        add("LM Studio reachable", _check_url_reachable(lmstudio_url), "connect")

    if check_hub:
        base = os.getenv("AAS_API_BASE_URL", "http://localhost:8000").rstrip("/")
        endpoints = ["/health", "/config/all"]
        for endpoint in endpoints:
            url = f"{base}{endpoint}"
            status = _http_status(url)
            ok = status is not None and 200 <= status < 300
            detail = (
                f"{url} ({status})" if status is not None else f"{url} (unreachable)"
            )
            add(f"Hub {endpoint}", ok, detail)

    click.echo("AAS Doctor:")
    for label, ok, detail in checks:
        status_icon = "✓" if ok else "✖"
        click.echo(f"  {status_icon} {label} ({detail})")

    failures = [c for c in checks if not c[1]]
    if failures:
        raise SystemExit(1)


# ============================================================================
# Setup (interactive .env helper)
# ============================================================================


@cli.command()
@click.option(
    "--env-path", type=click.Path(path_type=Path), default=None, help="Path to .env"
)
@click.option(
    "--non-interactive", is_flag=True, help="Use defaults and existing values only"
)
@click.option(
    "--set",
    "set_values",
    multiple=True,
    help="Set KEY=VALUE entries (repeatable). Example: --set OPENAI_API_KEY=sk-... --set AAS_PREFER_LOCAL_LLM=1",
)
def setup(env_path: Optional[Path], non_interactive: bool, set_values: tuple[str, ...]):
    """Interactive setup to create/update .env for AAS."""
    target = env_path or find_workspace_env(PROJECT_ROOT) or (PROJECT_ROOT / ".env")
    if not target.exists():
        if non_interactive or set_values:
            target.parent.mkdir(parents=True, exist_ok=True)
        else:
            if not click.confirm(f"Create {target}?", default=True):
                click.echo("Setup cancelled.")
                return
            target.parent.mkdir(parents=True, exist_ok=True)

    lines = _load_env_lines(target)
    set_map: dict[str, str] = {}
    for item in set_values:
        if "=" not in item:
            raise click.UsageError(f"--set expects KEY=VALUE (got: {item})")
        key, value = item.split("=", 1)
        set_map[key.strip()] = value

    if set_map:
        for key, value in set_map.items():
            lines = _set_env_kv(lines, key, value)

    existing_openai = (
        _get_env_value(lines, "OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    )
    existing_prefer_local = _env_truthy(
        _get_env_value(lines, "AAS_PREFER_LOCAL_LLM")
        or os.getenv("AAS_PREFER_LOCAL_LLM")
    )
    existing_ollama = (
        _get_env_value(lines, "OLLAMA_URL")
        or os.getenv("OLLAMA_URL")
        or "http://localhost:11434"
    )
    existing_lmstudio = (
        _get_env_value(lines, "LM_STUDIO_URL")
        or os.getenv("LM_STUDIO_URL")
        or "http://localhost:1234"
    )

    if not non_interactive and not set_map:
        if click.confirm("Configure OPENAI_API_KEY?", default=bool(existing_openai)):
            key = click.prompt(
                "OPENAI_API_KEY",
                default=existing_openai,
                hide_input=True,
                show_default=bool(existing_openai),
            )
            if key:
                lines = _set_env_kv(lines, "OPENAI_API_KEY", key)

        prefer_local = click.confirm(
            "Prefer local LLMs (Ollama/LM Studio)?",
            default=existing_prefer_local,
        )
        lines = _set_env_kv(lines, "AAS_PREFER_LOCAL_LLM", "1" if prefer_local else "0")

        if prefer_local:
            ollama_url = click.prompt("OLLAMA_URL", default=existing_ollama)
            lmstudio_url = click.prompt("LM_STUDIO_URL", default=existing_lmstudio)
            lines = _set_env_kv(lines, "OLLAMA_URL", ollama_url)
            lines = _set_env_kv(lines, "LM_STUDIO_URL", lmstudio_url)
    else:
        if existing_openai:
            lines = _set_env_kv(lines, "OPENAI_API_KEY", existing_openai)
        lines = _set_env_kv(
            lines, "AAS_PREFER_LOCAL_LLM", "1" if existing_prefer_local else "0"
        )
        if existing_prefer_local:
            lines = _set_env_kv(lines, "OLLAMA_URL", existing_ollama)
            lines = _set_env_kv(lines, "LM_STUDIO_URL", existing_lmstudio)

    if lines:
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        target.write_text("", encoding="utf-8")

    click.echo(f"Saved {target}")


# ============================================================================
# Task Management Commands
# ============================================================================


@cli.group()
def task():
    """Task management operations (claim, list, status, complete)"""
    pass


@task.command("list")
@click.option(
    "--status",
    type=TaskStatusParamType(),
    help="Filter by task status",
)
@click.option(
    "--priority",
    type=TaskPriorityParamType(),
    help="Filter by priority",
)
@click.option("--limit", type=int, default=20, help="Maximum tasks to display")
@click.pass_context
def task_list(ctx, status, priority, limit):
    """List tasks with optional filters"""
    hub = ctx.obj["hub"]

    try:
        guild = getattr(hub.tasks, "guild", None)
        if guild is None:
            raise RuntimeError("Guild manager is not initialized")
        _, tasks, _ = guild.parse_board()

        # Apply filters
        if status:
            tasks = [t for t in tasks if _normalize_task_status(t["status"]) == status]
        if priority:
            tasks = [t for t in tasks if _normalize_priority(t["priority"]) == priority]

        tasks = tasks[:limit]

        if not tasks:
            click.echo("📋 No tasks found matching criteria")
            return

        click.echo(f"\n📋 Found {len(tasks)} task(s):\n")
        click.echo(f"{'ID':<12} {'Priority':<10} {'Status':<15} {'Title':<40}")
        click.echo("=" * 80)

        for t in tasks:
            # Color-code by priority
            priority_key = _normalize_priority(t["priority"])
            priority_color = {
                "urgent": "red",
                "high": "yellow",
                "medium": "white",
                "low": "cyan",
            }.get(priority_key, "white")

            status_key = _normalize_task_status(t["status"])
            status_icon = {
                "queued": "⏳",
                "in progress": "🔄",
                "done": "✅",
                "blocked": "🚫",
            }.get(status_key, "•")

            priority_styled = click.style(priority_key.upper(), fg=priority_color)
            click.echo(
                f"{t['id']:<12} "
                f"{priority_styled:<10} "
                f"{status_icon} {t['status']:<13} "
                f"{t['title'][:38]}"
            )

        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error listing tasks: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@task.command("unbatched")
@click.option("--limit", type=int, default=10, help="Maximum tasks to display")
@click.pass_context
def task_unbatched(ctx, limit):
    """List tasks eligible for batching"""
    hub = ctx.obj["hub"]

    try:
        unbatched = hub.tasks.find_unbatched_tasks(max_count=limit)
        if not unbatched:
            click.echo("📋 No unbatched tasks found")
            return

        click.echo(f"\n📋 Found {len(unbatched)} unbatched task(s):\n")
        for task in unbatched:
            click.echo(
                f"  • {task['id']} [{task['priority'].upper()}]: {task['title']}"
            )
            if task.get("depends_on") and task.get("depends_on") != "-":
                click.echo(f"    Dependencies: {task['depends_on']}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error listing unbatched tasks: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@task.command("next")
@click.option("--exclude-batched", is_flag=True, help="Skip tasks already batched")
@click.pass_context
def task_next(ctx, exclude_batched):
    """Show the next claimable task"""
    hub = ctx.obj["hub"]

    try:
        task = hub.tasks.find_next_claimable_task(exclude_batched=exclude_batched)
        if not task:
            click.echo("❌ No claimable tasks found")
            return

        click.echo("\n🎯 Next claimable task:\n")
        click.echo(f"ID: {task['id']}")
        click.echo(f"Title: {task['title']}")
        click.echo(f"Priority: {task['priority']}")
        click.echo(f"Status: {task.get('status', 'N/A')}")
        click.echo(f"Assignee: {task.get('assignee', 'N/A')}")
        click.echo(f"Dependencies: {task.get('depends_on', 'N/A')}")

        if not exclude_batched and hub.tasks._is_task_batched(task["id"]):
            click.echo("\n⚠️  Note: This task has been batched for planning")

        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error finding next task: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@task.command("claim")
@click.argument("task_id", required=False, type=TaskIdParamType())
@click.option("--actor", default="GitHub Copilot", help="Actor claiming the task")
@click.pass_context
def task_claim(ctx, task_id, actor):
    """
    Claim a task (auto-selects next available if no ID provided)

    Examples:
        aas task claim              # Auto-claim next task
        aas task claim AAS-123      # Claim specific task
    """
    hub = ctx.obj["hub"]

    try:
        if task_id:
            result = hub.tasks.claim_task(task_id=task_id, actor_name=actor)
        else:
            result = hub.tasks.claim_task(actor_name=actor)

        if result:
            click.echo("\n✅ Successfully claimed task:")
            click.echo(f"   ID: {result['id']}")
            click.echo(f"   Title: {result['title']}")
            click.echo(f"   Actor: {actor}")
            click.echo(
                f"   Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            )
        else:
            click.echo("❌ Failed to claim task (may not exist or already claimed)")
            sys.exit(1)

    except Exception as e:
        click.echo(f"❌ Error claiming task: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@task.command("status")
@click.argument("task_id", type=TaskIdParamType())
@click.pass_context
def task_status(ctx, task_id):
    """Get detailed status for a specific task"""
    hub = ctx.obj["hub"]

    try:
        status = hub.tasks.get_task_status(task_id)

        if not status or "error" in status:
            message = status.get("error") if status else f"Task {task_id} not found"
            click.echo(f"❌ {message}")
            sys.exit(1)

        click.echo(f"\n📊 Task Status: {task_id}\n")
        click.echo(f"{'=' * 60}")
        click.echo(f"Title:        {status['title']}")
        click.echo(f"Priority:     {status['priority']}")
        click.echo(f"Status:       {status['status']}")
        click.echo(f"Assignee:     {status['assignee']}")
        click.echo(f"Dependencies: {status['depends_on']}")
        click.echo(f"Created:      {status['created']}")
        click.echo(f"Updated:      {status['updated']}")
        click.echo(f"{'=' * 60}\n")

    except Exception as e:
        click.echo(f"❌ Error getting task status: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@task.command("complete")
@click.argument("task_id", type=TaskIdParamType())
@click.pass_context
def task_complete(ctx, task_id):
    """Mark a task as completed"""
    hub = ctx.obj["hub"]

    try:
        success = hub.tasks.complete_task(task_id)

        if success:
            click.echo(f"✅ Task {task_id} marked as complete")
        else:
            click.echo(f"❌ Failed to complete task {task_id}")
            sys.exit(1)

    except Exception as e:
        click.echo(f"❌ Error completing task: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@task.command("add")
@click.argument("title")
@click.option(
    "--priority",
    type=TaskPriorityParamType(),
    default="medium",
    show_default=True,
    help="Task priority",
)
@click.option(
    "--type",
    "task_type",
    default="feature",
    show_default=True,
    help="Task type label",
)
@click.option(
    "--description",
    default="",
    help="Task description",
)
@click.option(
    "--depends",
    default="-",
    help="Comma-separated dependency IDs (e.g., AAS-001,AAS-002)",
)
@click.pass_context
def task_add(ctx, title, priority, task_type, description, depends):
    """Create a new task"""
    hub = ctx.obj["hub"]

    try:
        depends_value = (depends or "-").strip()
        if depends_value and depends_value != "-":
            deps = [d.strip() for d in depends_value.split(",") if d.strip()]
            invalid = [d for d in deps if not TASK_ID_RE.match(d)]
            if invalid:
                click.echo(f"❌ Invalid dependency IDs: {', '.join(invalid)}", err=True)
                sys.exit(1)
            depends_value = ", ".join([d.upper() for d in deps])
        else:
            depends_value = "-"

        task_id = hub.tasks.add_task(
            priority=priority,
            title=title,
            description=description,
            depends_on=depends_value,
            task_type=task_type,
        )
        click.echo(f"✅ Task created: {task_id}")
    except Exception as e:
        click.echo(f"❌ Error creating task: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


# ============================================================================
# Batch Processing Commands
# ============================================================================


@cli.group()
def batch():
    """Batch processing operations (submit, status, results)"""
    pass


@batch.command("submit")
@click.argument("task_ids", nargs=-1, required=True, type=TaskIdParamType())
@click.option("--description", help="Batch description")
@click.pass_context
def batch_submit(ctx, task_ids, description):
    """
    Submit tasks to OpenAI Batch API

    Example:
        aas batch submit AAS-123 AAS-124 AAS-125
    """
    hub = ctx.obj["hub"]

    try:
        click.echo(f"🚀 Submitting {len(task_ids)} task(s) to batch processing...")

        # Use asyncio to run async batch operation
        import asyncio

        async def submit_all():
            results = []
            for task_id in task_ids:
                batch_id = await hub.tasks.batch_task(task_id)
                results.append((task_id, batch_id))
            return results

        results = asyncio.run(submit_all())

        failures = [task_id for task_id, batch_id in results if not batch_id]
        click.echo("\n✅ Batch submission complete:\n")
        for task_id, batch_id in results:
            status = batch_id or "FAILED"
            click.echo(f"   {task_id} → {status}")
        click.echo("")
        if failures:
            click.echo(
                f"❌ Failed to batch {len(failures)} task(s): {', '.join(failures)}"
            )
            sys.exit(1)

    except Exception as e:
        click.echo(f"❌ Error submitting batch: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@batch.command("all")
@click.option("--max", "max_tasks", type=int, default=20, show_default=True)
@click.pass_context
def batch_all(ctx, max_tasks):
    """Batch all eligible unbatched tasks"""
    hub = ctx.obj["hub"]

    try:
        click.echo(f"🚀 Batching up to {max_tasks} task(s)...")

        import asyncio

        batch_id = asyncio.run(hub.tasks.batch_multiple_tasks(max_tasks=max_tasks))

        if not batch_id:
            click.echo("📋 No eligible tasks to batch")
            return

        click.echo(f"✅ Tasks batched successfully: {batch_id}")

    except Exception as e:
        click.echo(f"❌ Error batching tasks: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@batch.command("status")
@click.argument("batch_id")
@click.pass_context
def batch_status(ctx, batch_id):
    """Get status of a batch job"""
    hub = ctx.obj["hub"]

    try:
        if not getattr(hub, "batch", None):
            click.echo("❌ Batch manager not initialized", err=True)
            sys.exit(1)
        status = hub.batch.get_status(batch_id)

        click.echo(f"\n📊 Batch Status: {batch_id}\n")
        click.echo(f"{'=' * 60}")
        click.echo(f"Status:         {status['status']}")
        click.echo(f"Total Requests: {status['request_counts']['total']}")
        click.echo(f"Completed:      {status['request_counts']['completed']}")
        click.echo(f"Failed:         {status['request_counts']['failed']}")
        click.echo(f"Created:        {status['created_at']}")
        if status["completed_at"]:
            click.echo(f"Completed:      {status['completed_at']}")
        click.echo(f"{'=' * 60}\n")

    except Exception as e:
        click.echo(f"❌ Error getting batch status: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


# ============================================================================
# Automation Commands
# ============================================================================


@cli.group()
def automate():
    """Automation helpers (goal decomposition, batch workflow)."""
    pass


@automate.command("goal")
@click.argument("goal")
@click.option(
    "--priority",
    type=TaskPriorityParamType(),
    default="medium",
    show_default=True,
)
@click.option("--task-type", "task_type", default="feature", show_default=True)
@click.option("--batch/--no-batch", default=False, show_default=True)
@click.pass_context
def automate_goal(ctx, goal, priority, task_type, batch):
    """Decompose a goal into a quest and optionally submit batches."""
    hub = ctx.obj["hub"]

    try:
        import asyncio

        run = asyncio.run(
            hub.integration_engine.run_goal(
                goal, priority=priority, task_type=task_type, batch=batch
            )
        )

        click.echo("✅ Automation run created\n")
        click.echo(f"Goal:     {run.goal}")
        click.echo(f"Quest ID: {run.quest_id}")
        click.echo(f"Tasks:    {', '.join(run.task_ids) if run.task_ids else '-'}")
        click.echo(f"Batch ID: {run.batch_id or '-'}")
        if run.errors:
            click.echo(f"Errors:   {', '.join(run.errors)}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error running automation goal: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@automate.command("pipeline")
@click.argument("goal")
@click.option(
    "--priority",
    type=TaskPriorityParamType(),
    default="medium",
    show_default=True,
)
@click.option("--task-type", "task_type", default="feature", show_default=True)
@click.option("--batch/--no-batch", default=True, show_default=True)
@click.option("--wait/--no-wait", "wait_for_batch", default=False, show_default=True)
@click.option("--propose/--no-propose", default=False, show_default=True)
@click.option("--implement/--no-implement", default=False, show_default=True)
@click.option("--poll-interval", type=float, default=300.0, show_default=True)
@click.option("--timeout", type=float, default=3600.0, show_default=True)
@click.pass_context
def automate_pipeline(
    ctx,
    goal,
    priority,
    task_type,
    batch,
    wait_for_batch,
    propose,
    implement,
    poll_interval,
    timeout,
):
    """Run a multi-stage automation pipeline."""
    hub = ctx.obj["hub"]

    try:
        import asyncio
        from core.cli_automation_service import CLIAutomationService

        service = CLIAutomationService(hub.integration_engine)
        run = asyncio.run(
            service.run_pipeline(
                goal,
                priority=priority,
                task_type=task_type,
                batch=batch,
                wait_for_batch=wait_for_batch,
                propose=propose,
                poll_interval_s=poll_interval,
                timeout_s=timeout,
                implement=implement,
            )
        )

        click.echo("✅ Pipeline run complete\n")
        click.echo(f"Run ID:  {run.get('run_id', '-')}")
        click.echo(f"Status:  {run.get('status', '-')}")
        click.echo(f"Goal:    {run.get('goal', '-')}")
        click.echo(f"Quest:   {run.get('quest_id') or '-'}")
        click.echo(f"Tasks:   {', '.join(run.get('task_ids', [])) if run.get('task_ids') else '-'}")
        click.echo(f"Batches: {', '.join(run.get('batch_ids', [])) if run.get('batch_ids') else '-'}")
        if run.get("stage_results"):
            click.echo("Stages:")
            for stage in run["stage_results"]:
                click.echo(f"  - {stage.get('stage', '-')}: {stage.get('status', '-')}")
                if stage.get("errors"):
                    click.echo(f"    errors: {', '.join(stage['errors'])}")
                if stage.get("warnings"):
                    click.echo(f"    warnings: {', '.join(stage['warnings'])}")
        if run.get("errors"):
            click.echo(f"Errors: {', '.join(run['errors'])}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error running pipeline: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@automate.command("list")
@click.option("--limit", type=int, default=20, show_default=True)
@click.pass_context
def automate_list(ctx, limit):
    """List recent pipeline runs."""
    hub = ctx.obj["hub"]

    try:
        runs = hub.integration_engine.list_pipeline_runs()
        if limit:
            runs = runs[-limit:]

        if not runs:
            click.echo("No pipeline runs found.")
            return

        click.echo("📂 Pipeline runs\n")
        for entry in runs:
            run_id = entry.get("run_id")
            status = entry.get("status")
            stage = entry.get("current_stage") or "-"
            goal = entry.get("goal") or "-"
            progress = entry.get("progress")
            if isinstance(progress, (float, int)):
                progress_text = f"{progress:.0%}"
            else:
                progress_text = "-"
            click.echo(f"- {run_id} | {status} | {stage} | {progress_text} | {goal}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error listing pipeline runs: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@automate.command("status")
@click.argument("run_id")
@click.pass_context
def automate_status(ctx, run_id):
    """Show status for a pipeline run."""
    hub = ctx.obj["hub"]

    try:
        run = hub.integration_engine.get_pipeline_run(run_id)
        if not run:
            click.echo(f"❌ Pipeline run not found: {run_id}", err=True)
            sys.exit(1)

        click.echo("📌 Pipeline status\n")
        click.echo(f"Run ID:  {run.run_id}")
        click.echo(f"Status:  {run.status}")
        click.echo(f"Stage:   {run.current_stage}")
        click.echo(f"Goal:    {run.goal}")
        click.echo(f"Quest:   {run.quest_id or '-'}")
        click.echo(f"Tasks:   {', '.join(run.task_ids) if run.task_ids else '-'}")
        click.echo(f"Batches: {', '.join(run.batch_ids) if run.batch_ids else '-'}")
        click.echo(f"Progress: {run.progress:.0%}")
        if run.stage_results:
            click.echo("Stages:")
            for stage in run.stage_results:
                click.echo(f"  - {stage.stage}: {stage.status}")
        if run.errors:
            click.echo(f"Errors: {', '.join(run.errors)}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error fetching pipeline status: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@automate.command("pause")
@click.argument("run_id")
@click.option("--reason", default="", show_default=True)
@click.pass_context
def automate_pause(ctx, run_id, reason):
    """Pause a pipeline run."""
    hub = ctx.obj["hub"]

    try:
        import asyncio

        result = asyncio.run(
            hub.integration_engine.pause_pipeline(run_id, reason=reason.strip() or None)
        )
        if not result:
            click.echo(f"❌ Pipeline run not found: {run_id}", err=True)
            sys.exit(1)

        click.echo("⏸️  Pipeline paused\n")
        click.echo(f"Run ID:  {result.run_id}")
        click.echo(f"Status:  {result.status}")
        click.echo(f"Stage:   {result.current_stage}")
        if reason:
            click.echo(f"Reason:  {reason}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error pausing pipeline: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@automate.command("resume")
@click.argument("run_id")
@click.option("--force", is_flag=True, help="Resume even if failed or completed")
@click.pass_context
def automate_resume(ctx, run_id, force):
    """Resume a pipeline run from its persisted state."""
    hub = ctx.obj["hub"]

    try:
        import asyncio
        from core.cli_automation_service import CLIAutomationService

        service = CLIAutomationService(hub.integration_engine)
        run = asyncio.run(service.resume_pipeline(run_id, force=force))
        if not run:
            click.echo(f"❌ Pipeline run not found: {run_id}", err=True)
            sys.exit(1)

        click.echo("✅ Pipeline resume complete\n")
        click.echo(f"Run ID:  {run.get('run_id', '-')}")
        click.echo(f"Status:  {run.get('status', '-')}")
        click.echo(f"Goal:    {run.get('goal', '-')}")
        click.echo(f"Quest:   {run.get('quest_id') or '-'}")
        click.echo(f"Tasks:   {', '.join(run.get('task_ids', [])) if run.get('task_ids') else '-'}")
        click.echo(f"Batches: {', '.join(run.get('batch_ids', [])) if run.get('batch_ids') else '-'}")
        if run.get("stage_results"):
            click.echo("Stages:")
            for stage in run["stage_results"]:
                click.echo(f"  - {stage.get('stage', '-')}: {stage.get('status', '-')}")
                if stage.get("errors"):
                    click.echo(f"    errors: {', '.join(stage['errors'])}")
                if stage.get("warnings"):
                    click.echo(f"    warnings: {', '.join(stage['warnings'])}")
        if run.get("errors"):
            click.echo(f"Errors: {', '.join(run['errors'])}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error resuming pipeline: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@automate.command("batch-workflow")
@click.option("--dry-run", is_flag=True, help="Preview workflow without changes")
@click.option("--force", is_flag=True, help="Reprocess already recycled batches")
@click.option("--no-auto-clear", is_flag=True, help="Skip batch auto-clear step")
@click.pass_context
def automate_batch_workflow(ctx, dry_run, force, no_auto_clear):
    """Run batch auto-clear + recycle pipeline."""
    hub = ctx.obj["hub"]

    try:
        import asyncio

        result = asyncio.run(
            hub.integration_engine.run_batch_workflow(
                dry_run=dry_run, force_recycle=force, auto_clear=not no_auto_clear
            )
        )

        click.echo("✅ Batch workflow complete\n")
        if result.clear_result:
            click.echo(
                f"Auto-clear retrieved: {result.clear_result.get('stats', {}).get('batches_retrieved', 0)}"
            )
        click.echo(
            f"Recycle tasks created: {result.recycle_stats.get('tasks_created', 0)}"
        )
        if result.errors:
            click.echo(f"Errors: {', '.join(result.errors)}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error running batch workflow: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@automate.command("batch-quest")
@click.argument("quest_id", type=QuestIdParamType())
@click.option(
    "--include-non-queued",
    is_flag=True,
    help="Include tasks that are not queued",
)
@click.option("--dry-run", is_flag=True, help="Preview without submitting batch")
@click.option("--max-tasks", type=int, help="Limit number of tasks to batch")
@click.pass_context
def automate_batch_quest(ctx, quest_id, include_non_queued, dry_run, max_tasks):
    """Submit all tasks in a quest as a single batch."""
    hub = ctx.obj["hub"]

    try:
        import asyncio
        from core.cli_automation_service import CLIAutomationService

        service = CLIAutomationService(hub.integration_engine)
        result = asyncio.run(
            service.batch_quest(
                quest_id,
                include_non_queued=include_non_queued,
                dry_run=dry_run,
                max_tasks=max_tasks,
            )
        )

        click.echo("✅ Quest batch submitted\n")
        click.echo(f"Quest ID: {result.get('quest_id', '-')}")
        if result.get("task_ids"):
            click.echo("Tasks:")
            for task_id in result["task_ids"]:
                click.echo(f"  - {task_id}")
        else:
            click.echo("Tasks:    -")
        click.echo(f"Batch ID: {result.get('batch_id') or '-'}")
        if result.get("errors"):
            click.echo(f"Errors:   {', '.join(result['errors'])}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error batching quest: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


# ============================================================================
# Workspace Management Commands
# ============================================================================


@cli.group()
def workspace():
    """Workspace health and cleanup operations"""
    pass


@workspace.command("scan")
@click.pass_context
def workspace_scan(ctx):
    """Scan workspace for health issues"""
    hub = ctx.obj["hub"]

    try:
        click.echo("🔍 Scanning workspace...\n")

        # Scan for duplicates
        duplicates = hub.workspace.find_duplicates()
        if duplicates:
            click.echo(f"⚠️  Found {len(duplicates)} sets of duplicate files")

        # Scan for large files
        large_files = hub.workspace.find_large_files(min_size_mb=10)
        if large_files:
            click.echo(f"📦 Found {len(large_files)} large files (>10MB)")

        # Overall health
        health = hub.get_health_summary()
        status_icon = {"healthy": "✅", "degraded": "⚠️", "error": "❌"}.get(
            health["overall_status"], "•"
        )

        click.echo(f"\n{status_icon} Overall Status: {health['overall_status']}\n")

    except Exception as e:
        click.echo(f"❌ Error scanning workspace: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@workspace.command("duplicates")
@click.option("--limit", type=int, default=10, show_default=True)
@click.option("--show-paths", is_flag=True, help="List duplicate file paths")
@click.pass_context
def workspace_duplicates(ctx, limit, show_paths):
    """List duplicate files by content hash"""
    hub = ctx.obj["hub"]

    try:
        duplicates = hub.workspace.find_duplicates()
        if not duplicates:
            click.echo("✅ No duplicate files found")
            return

        items = sorted(duplicates.items(), key=lambda item: len(item[1]), reverse=True)
        if limit:
            items = items[:limit]

        root = hub.workspace.workspace_root

        def rel_path(path):
            try:
                return str(path.relative_to(root))
            except Exception:
                return str(path)

        click.echo(f"\n📂 Found {len(duplicates)} duplicate set(s):\n")
        for file_hash, paths in items:
            click.echo(f"  • Hash {file_hash[:8]}...: {len(paths)} copies")
            if show_paths:
                for path in paths:
                    click.echo(f"    - {rel_path(path)}")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error listing duplicates: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@workspace.command("report")
@click.option(
    "--output",
    default="artifacts/workspace_health.json",
    show_default=True,
    help="Save report to this path",
)
@click.pass_context
def workspace_report(ctx, output):
    """Generate and save a workspace health report"""
    hub = ctx.obj["hub"]

    try:
        report = hub.workspace.generate_workspace_report()
        hub.workspace.save_report(report, output_path=output)

        click.echo(f"\nHealth Score: {report['health_score']}")
        click.echo(
            f"Duplicates: {report['duplicates']['redundant_files']} files ({report['duplicates']['wasted_space_mb']} MB wasted)"
        )
        click.echo(f"Temp Files: {report['temp_files']['count']} files")
        if report["runaway_bot_check"]["is_runaway"]:
            click.echo("⚠️  Runaway bot activity detected")
        else:
            click.echo("✅ No runaway bot activity detected")
        click.echo(f"\n✅ Report saved to {output}\n")

    except Exception as e:
        click.echo(f"❌ Error generating workspace report: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@workspace.command("runaway")
@click.option(
    "--window",
    "time_window_minutes",
    type=int,
    default=5,
    show_default=True,
    help="Minutes to inspect for runaway activity",
)
@click.pass_context
def workspace_runaway(ctx, time_window_minutes):
    """Detect runaway bot activity"""
    hub = ctx.obj["hub"]

    try:
        result = hub.workspace.detect_runaway_bot(
            time_window_minutes=time_window_minutes
        )

        if result["is_runaway"]:
            click.echo("🚨 Runaway bot activity detected!")
            click.echo(f"  Files per minute: {result['files_per_minute']}")
            click.echo(f"  Recent duplicates: {result['recent_duplicates']}")
        else:
            click.echo("✅ System behavior appears normal")
            click.echo(f"  Recent files: {result['recent_files_count']}")
            click.echo(f"  Creation rate: {result['files_per_minute']}/min")

    except Exception as e:
        click.echo(f"❌ Error checking runaway activity: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@workspace.command("defrag")
@click.option("--dry-run", is_flag=True, help="Show what would be moved")
@click.pass_context
def workspace_defrag(ctx, dry_run):
    """Consolidate workspace structure (builds, audits, docs)"""
    hub = ctx.obj["hub"]

    try:
        action = "DRY RUN: Would defrag" if dry_run else "Defragmenting"
        click.echo(f"🏗️  {action} workspace...")

        results = hub.workspace.defrag_workspace(dry_run=dry_run)

        if not results:
            click.echo("✅ Workspace already optimized.")
            return

        for res in results:
            click.echo(f"  • {res}")

    except Exception as e:
        click.echo(f"❌ Error defragmenting workspace: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@workspace.command("cleanup")
@click.option("--dry-run", is_flag=True, help="Show what would be deleted")
@click.pass_context
def workspace_cleanup(ctx, dry_run):
    """Remove duplicate and temporary files"""
    hub = ctx.obj["hub"]

    try:
        click.echo(f"🧹 Cleaning up workspace {'(DRY RUN)' if dry_run else ''}...")

        deleted_dupes = hub.workspace.cleanup_duplicates(dry_run=dry_run)
        deleted_temp = hub.workspace.cleanup_temp_files(dry_run=dry_run)

        click.echo("\n✅ Cleanup complete:")
        click.echo(f"   - Removed {len(deleted_dupes)} duplicate files")
        click.echo(f"   - Removed {len(deleted_temp)} temporary files\n")

    except Exception as e:
        click.echo(f"❌ Error cleaning workspace: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@workspace.command("audit")
@click.pass_context
def workspace_audit(ctx):
    """Run AI-readiness audit (type hints, docstrings)"""
    hub = ctx.obj["hub"]

    try:
        click.echo("\n🔍 Running AI-Readiness Audit...")
        from core.batch_gen import TaskGenerator

        # Mocking dependencies for audit
        tg = TaskGenerator(None, None, hub.config)

        import asyncio

        async def run_audit():
            return await tg.suggest_improvements()

        suggestions = asyncio.run(run_audit())
        ai_tasks = [s for s in suggestions if s.get("type") == "ai_readiness"]

        if ai_tasks:
            click.echo(f"Found {len(ai_tasks)} AI-readiness gaps:")
            for task in ai_tasks:
                click.echo(f"  - {task['title']}")
                click.echo(f"    {task['description']}")
        else:
            click.echo("✅ No AI-readiness gaps found!")
        click.echo("")

    except Exception as e:
        click.echo(f"❌ Error auditing workspace: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@cli.command("docs-generate")
def docs_generate():
    """Generate API documentation for core managers"""
    try:
        click.echo("\n📚 Generating API documentation...")
        from scripts.docs_generator import DocsGenerator

        generator = DocsGenerator()
        generator.run()
        click.echo("\n✅ Documentation generated in docs/api/")
    except Exception as e:
        click.echo(f"❌ Documentation generation failed: {e}", err=True)
        raise SystemExit(1)


@cli.command("devtoys")
@click.argument("task_name")
@click.option("--text", default="", help="Input text")
@click.option("--pattern", default="", help="Optional pattern")
def devtoys_cmd(task_name, text, pattern):
    """Run a DevToys utility"""
    try:
        click.echo(f"\n🛠️  Running DevToys task: {task_name}...")
        from plugins.devtoys.devtoys_plugin import DevToysPlugin
        from plugins.devtoys.config import DevToysConfig

        config = DevToysConfig(sdk_path=Path("."))
        plugin = DevToysPlugin(config)

        import asyncio

        result = asyncio.run(plugin.run_task(task_name, text=text, pattern=pattern))
        click.echo(f"\nResult:\n{result}")
    except Exception as e:
        click.echo(f"❌ DevToys command failed: {e}", err=True)
        raise SystemExit(1)


@cli.command("ngrok")
@click.argument("action", type=click.Choice(["start", "stop", "status"]))
@click.option("--port", type=int, default=8000, show_default=True)
def ngrok_cmd(action, port):
    """Manage ngrok tunnel"""
    try:
        from core.services import NgrokPlugin, NgrokConfig
        from pydantic import SecretStr
        import os

        auth_token = os.getenv("NGROK_AUTH_TOKEN", "dummy_token")
        config = NgrokConfig(auth_token=SecretStr(auth_token), port=port)
        plugin = NgrokPlugin(config)

        import asyncio

        if action == "start":
            click.echo(f"\n🚀 Starting ngrok tunnel on port {port}...")
            url = asyncio.run(plugin.start())
            if url:
                click.echo(f"✅ Tunnel started: {url}")
            else:
                click.echo("❌ Failed to start tunnel")
                raise SystemExit(1)
        elif action == "stop":
            click.echo("\n🛑 Stopping ngrok tunnel...")
            asyncio.run(plugin.stop())
            click.echo("✅ Tunnel stopped")
        elif action == "status":
            status = plugin.status
            click.echo("\n📊 ngrok Status:")
            click.echo(f"  Running: {status['is_running']}")
            click.echo(f"  URL: {status['public_url']}")
    except Exception as e:
        click.echo(f"❌ ngrok command failed: {e}", err=True)
        raise SystemExit(1)


# ============================================================================
# Multi-Client Commands
# ============================================================================


@cli.group()
def client():
    """Multi-client operations (register, heartbeat)"""
    pass


@client.command("heartbeat")
@click.option("--client-id", help="Custom client ID")
@click.pass_context
def client_heartbeat(ctx, client_id):
    """Start client heartbeat loop"""
    hub = ctx.obj["hub"]

    import socket
    import platform
    import asyncio

    if not client_id:
        client_id = f"client-{socket.gethostname()}-{platform.system().lower()}"

    hostname = socket.gethostname()
    click.echo(f"\n💓 Starting heartbeat for {client_id}...")

    hub.tasks.register_client(client_id, hostname)

    try:
        import psutil
    except ImportError:
        psutil = None
        click.echo("⚠️  psutil not found, metrics will be limited.")

    async def run_loop():
        while True:
            cpu = int(psutil.cpu_percent()) if psutil else 0
            mem = int(psutil.virtual_memory().percent) if psutil else 0

            hub.tasks.update_heartbeat(client_id, cpu, mem)
            hub.tasks.check_client_timeouts()

            click.echo(
                f"  [Heartbeat] {datetime.now().strftime('%H:%M:%S')} - CPU: {cpu}% MEM: {mem}%",
                nl=False,
            )
            click.echo("\r", nl=False)
            await asyncio.sleep(30)

    try:
        asyncio.run(run_loop())
    except KeyboardInterrupt:
        click.echo("\n🛑 Heartbeat stopped by user")


@client.command("subscribe")
@click.option("--client-id", help="Custom client ID")
@click.option(
    "--server",
    default="localhost:50051",
    show_default=True,
    help="gRPC server address",
)
@click.pass_context
def client_subscribe(ctx, client_id, server):
    """Subscribe to real-time task updates via gRPC"""

    import asyncio
    import socket

    if not client_id:
        client_id = f"subscriber-{socket.gethostname()}"

    async def run():
        import grpc
        from core.ipc.protos import bridge_pb2, bridge_pb2_grpc

        click.echo(f"\n📡 Subscribing to task updates as {client_id}...")

        async with grpc.aio.insecure_channel(server) as channel:
            stub = bridge_pb2_grpc.BridgeStub(channel)
            request_cls = getattr(bridge_pb2, "SubscribeRequest", None)
            if request_cls is None:
                raise RuntimeError("SubscribeRequest not available in bridge_pb2")
            request = request_cls(client_id=client_id)
            try:
                async for update in stub.SubscribeToTasks(request):
                    click.echo(
                        f"\n🔔 [TASK {update.event_type}] {update.task_id}: {update.title}"
                    )
                    click.echo(
                        f"   Status: {update.status} | Assignee: {update.assignee}"
                    )
                    click.echo(
                        f"   Time: {datetime.fromtimestamp(update.timestamp).strftime('%H:%M:%S')}"
                    )
            except grpc.aio.AioRpcError as e:
                click.echo(f"\n❌ gRPC Error: {e.details()}", err=True)

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        click.echo("\n👋 Unsubscribing...")


# ============================================================================
# Plugin Commands
# ============================================================================


@cli.group()
def plugin():
    """Plugin management operations"""
    pass


# ============================================================================
# Approval Commands
# ============================================================================


@cli.group()
def approvals():
    """Approval gate operations"""
    pass


# ============================================================================
# Research Commands
# ============================================================================


@cli.group()
def research():
    """Multi-modal research operations"""
    pass


# ============================================================================
# Dependency Commands
# ============================================================================


@cli.group()
def deps():
    """Dependency validation and audit"""
    pass


@deps.command("audit")
@click.option(
    "--output",
    default="artifacts/dependency_audit.json",
    show_default=True,
)
def deps_audit(output):
    """Audit imports vs requirements.txt"""
    from scripts.aas_dependency_audit import run_audit

    report = run_audit(Path(__file__).parent.parent)
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    click.echo(json.dumps(report, indent=2))


@research.command("run")
@click.option("--query", required=True, help="Research query")
@click.option("--image", "images", multiple=True, help="Image path (repeatable)")
@click.option("--code", "code_snippets", multiple=True, help="Code snippet")
@click.option("--no-web", is_flag=True, help="Disable web search")
@click.option("--code-analysis", is_flag=True, help="Enable code analysis")
@click.option("--max-sources", type=int, default=3, show_default=True)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["markdown", "json"], case_sensitive=False),
    default="markdown",
    show_default=True,
)
@click.option("--output", help="Write report to file")
@click.option("--local-vision", is_flag=True, help="Use local vision analysis")
@click.option("--store", is_flag=True, help="Store report in knowledge base")
def research_run(
    query,
    images,
    code_snippets,
    no_web,
    code_analysis,
    max_sources,
    output_format,
    output,
    local_vision,
    store,
):
    """Run a multi-modal research report"""
    from core.multimodal_research_service import (
        MultiModalResearchService,
        ResearchRequest,
    )

    hub = _create_cli_hub()
    service = MultiModalResearchService(config=hub.config, db=hub.db)

    request = ResearchRequest(
        query=query,
        include_web_search=not no_web,
        include_code_analysis=code_analysis,
        image_paths=list(images) if images else None,
        code_snippets=list(code_snippets) if code_snippets else None,
        max_sources=max_sources,
        output_format=output_format,
        use_local_vision=local_vision,
        store_to_knowledge=store,
    )

    result = asyncio.run(service.run(request))
    output_text = result.formatted

    if output:
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(output_text, encoding="utf-8")
        click.echo(f"✅ Report saved to {output_path}")
    else:
        click.echo(output_text)


@approvals.command("list")
@click.option("--status", help="Filter by status (pending/approved/rejected)")
@click.option("--task-id", help="Filter by task ID")
def approvals_list(status, task_id):
    """List approval requests"""
    hub = _create_cli_hub()
    approvals = hub.approvals.list(status=status, task_id=task_id)
    if not approvals:
        click.echo("No approvals found.")
        return

    click.echo("\n" + "=" * 70)
    click.echo("APPROVALS")
    click.echo("=" * 70)
    for approval in approvals:
        click.echo(
            f"{approval.approval_id} | {approval.task_id} | {approval.gate} | {approval.status}"
        )
    click.echo("")


@approvals.command("request")
@click.argument("task_id")
@click.option("--gate", default="claim", show_default=True)
@click.option("--requested-by", default="cli", show_default=True)
@click.option("--targets", default="", help="Comma-separated agent IDs")
@click.option("--metadata", default="{}", help="JSON metadata payload")
def approvals_request(task_id, gate, requested_by, targets, metadata):
    """Request an approval gate"""
    hub = _create_cli_hub()
    try:
        meta = json.loads(metadata) if metadata else {}
    except json.JSONDecodeError as exc:
        click.echo(f"❌ Invalid JSON for --metadata: {exc}", err=True)
        raise SystemExit(1)

    target_list = [t.strip() for t in targets.split(",") if t.strip()]
    approval = asyncio.run(
        hub.approvals.request(
            task_id=task_id,
            gate=gate,
            requested_by=requested_by,
            targets=target_list,
            metadata=meta,
        )
    )
    click.echo(f"✅ Approval requested: {approval.approval_id}")


@approvals.command("approve")
@click.argument("approval_id")
@click.option("--decided-by", default="cli", show_default=True)
@click.option("--note", default="")
def approvals_approve(approval_id, decided_by, note):
    """Approve a pending request"""
    hub = _create_cli_hub()
    approval = asyncio.run(hub.approvals.approve(approval_id, decided_by, note or None))
    if not approval:
        click.echo("❌ Approval not found", err=True)
        raise SystemExit(1)
    click.echo(f"✅ Approved {approval.approval_id}")


@approvals.command("reject")
@click.argument("approval_id")
@click.option("--decided-by", default="cli", show_default=True)
@click.option("--note", default="")
def approvals_reject(approval_id, decided_by, note):
    """Reject a pending request"""
    hub = _create_cli_hub()
    approval = asyncio.run(hub.approvals.reject(approval_id, decided_by, note or None))
    if not approval:
        click.echo("❌ Approval not found", err=True)
        raise SystemExit(1)
    click.echo(f"✅ Rejected {approval.approval_id}")


@plugin.command("list")
@click.option("-v", "--verbose", is_flag=True, help="Show detailed info")
def plugin_list(verbose):
    """List all discovered plugins"""
    from core.plugin_registry import get_plugin_registry
    from core.plugin_manifest import load_manifest

    plugins = get_plugin_registry()
    if not plugins:
        click.echo("No plugins discovered.")
        return

    click.echo(f"\n{'Plugin Name':<30} {'Enabled':<10} {'Path'}")
    click.echo("-" * 80)

    for meta in plugins:
        enabled = "✓ Yes" if meta.enabled else "✗ No"
        click.echo(f"{meta.name:<30} {enabled:<10} {meta.path}")

        if verbose:
            manifest = load_manifest(meta.path)
            if manifest:
                click.echo(f"  Version: {manifest.get('version', 'unknown')}")
                click.echo(f"  Description: {manifest.get('description', 'N/A')}")
                caps = manifest.get("capabilities", [])
                if caps:
                    cap_names = []
                    for c in caps:
                        if isinstance(c, dict):
                            cap_names.append(c.get("name", ""))
                        else:
                            cap_names.append(str(c))
                    click.echo(
                        f"  Capabilities: {', '.join([c for c in cap_names if c])}"
                    )
            else:
                click.echo("  Manifest: not found")
            click.echo("")


@plugin.command("validate")
@click.argument("plugin_name", required=False)
def plugin_validate(plugin_name):
    """Validate plugin manifests and structure"""
    from core.cli_automation_service import CLIAutomationService

    service = CLIAutomationService(integration_engine=None)
    result = service.validate_plugins(plugin_name)

    if not result["plugins"]:
        click.echo(f"No plugins found matching '{plugin_name}'")
        return

    click.echo(f"\nValidating {result['count']} plugin(s)...\n")

    for plugin_result in result["plugins"]:
        click.echo(f"Validating: {plugin_result['name']}")

        if plugin_result["status"] == "missing_manifest":
            click.echo(
                "  ❌ Manifest not found (aas-plugin.json, manifest.json, or pyproject.toml)"
            )
            click.echo("")
            continue

        if plugin_result["errors"]:
            click.echo(f"  ❌ Manifest validation errors: {', '.join(plugin_result['errors'])}")
        else:
            click.echo("  ✓ Manifest valid")
        if plugin_result["warnings"]:
            click.echo(f"  ⚠️  Manifest warnings: {', '.join(plugin_result['warnings'])}")
        manifest = plugin_result["manifest"]
        click.echo(f"    Name: {manifest.get('name')}")
        click.echo(f"    Version: {manifest.get('version')}")
        click.echo(f"    Capabilities: {plugin_result.get('capability_count', 0)}")

        click.echo("")


@plugin.command("test")
@click.argument("plugin_name")
def plugin_test(plugin_name):
    """Test a specific plugin by loading and starting it"""
    from core.plugin_manager import PluginManager

    async def run_test():
        hub = _create_cli_hub()
        plugin_mgr = PluginManager(hub)
        discovered = plugin_mgr.discover()

        plugin_found = any(p.meta.name == plugin_name for p in discovered)
        if not plugin_found:
            click.echo(f"❌ Plugin '{plugin_name}' not found")
            click.echo(
                f"Available plugins: {', '.join(p.meta.name for p in discovered)}"
            )
            return 1

        click.echo(f"Starting {plugin_name}...")
        instance = await plugin_mgr.start_plugin(plugin_name)

        if instance:
            click.echo(f"✓ {plugin_name} started successfully")
            if hasattr(instance, "health_check"):
                try:
                    health = await instance.health_check()
                    click.echo(f"Health check: {health}")
                except Exception as e:
                    click.echo(f"Health check failed: {e}")
        else:
            record = plugin_mgr._registry.get(plugin_name)
            error = record.error if record else "Unknown error"
            click.echo(f"❌ Failed to start {plugin_name}: {error}")
            return 1

        if instance:
            await plugin_mgr.stop_plugin(plugin_name)
            click.echo(f"✓ {plugin_name} stopped cleanly")
        return 0

    import asyncio

    raise SystemExit(asyncio.run(run_test()))


@plugin.command("capabilities")
def plugin_capabilities():
    """Show all plugin capabilities"""
    from core.plugin_manager import PluginManager

    hub = _create_cli_hub()
    plugin_mgr = PluginManager(hub)
    plugin_mgr.discover()
    capabilities = plugin_mgr.capabilities.summary()

    if not capabilities:
        click.echo("No capabilities registered")
        return

    click.echo("\n" + "=" * 60)
    click.echo("PLUGIN CAPABILITIES")
    click.echo("=" * 60 + "\n")

    for cap_name, providers in capabilities.items():
        click.echo(f"📦 {cap_name}")
        for provider in providers:
            click.echo(f"  └─ {provider['plugin']} (v{provider['version']})")
            contracts = provider.get("contracts", [])
            if contracts:
                click.echo(f"     Contracts: {len(contracts)}")
        click.echo("")


@plugin.command("updates")
@click.argument("plugin_name", required=False)
def plugin_updates(plugin_name):
    """Check for plugin updates"""

    async def run_updates():
        hub = _create_cli_hub()
        runtime = hub.plugin_runtime
        updates = await runtime.check_updates(plugin_name)
        if not updates:
            click.echo("No plugin updates found.")
            return 0

        click.echo("\n" + "=" * 80)
        click.echo("PLUGIN UPDATES")
        click.echo("=" * 80)
        click.echo(
            f"{'ID':<28} {'Update':<8} {'Auto':<6} {'Current':<12} {'Latest':<12}"
        )
        click.echo("-" * 80)
        for update in updates:
            update_available = "yes" if update.get("update_available") else "no"
            auto = "yes" if update.get("auto_update") else "no"
            current = (update.get("current_commit") or "-")[:10]
            latest = (update.get("latest_commit") or "-")[:10]
            click.echo(
                f"{update.get('id', ''):<28} {update_available:<8} {auto:<6} {current:<12} {latest:<12}"
            )
        click.echo("")
        return 0

    import asyncio

    raise SystemExit(asyncio.run(run_updates()))


@plugin.command("update")
@click.argument("plugin_name", required=False)
@click.option(
    "--auto",
    "respect_auto",
    is_flag=True,
    help="Only update plugins with auto_update=true in the catalog",
)
@click.option("--check", is_flag=True, help="Check for updates without installing")
def plugin_update(plugin_name, respect_auto, check):
    """Apply plugin updates"""

    async def run_update():
        hub = _create_cli_hub()
        runtime = hub.plugin_runtime
        if check:
            updates = await runtime.check_updates(plugin_name)
            if not updates:
                click.echo("No plugin updates found.")
                return 0

            click.echo("\n" + "=" * 80)
            click.echo("PLUGIN UPDATES")
            click.echo("=" * 80)
            click.echo(
                f"{'ID':<28} {'Update':<8} {'Auto':<6} {'Current':<12} {'Latest':<12}"
            )
            click.echo("-" * 80)
            for update in updates:
                update_available = "yes" if update.get("update_available") else "no"
                auto = "yes" if update.get("auto_update") else "no"
                current = (update.get("current_commit") or "-")[:10]
                latest = (update.get("latest_commit") or "-")[:10]
                click.echo(
                    f"{update.get('id', ''):<28} {update_available:<8} {auto:<6} {current:<12} {latest:<12}"
                )
            click.echo("")
            return 0
        results = await runtime.update_plugins(
            plugin_name, respect_auto_update=respect_auto
        )
        if not results:
            click.echo("No plugin updates applied.")
            return 0
        click.echo(json.dumps(results, indent=2))
        return 0

    import asyncio

    raise SystemExit(asyncio.run(run_update()))


@plugin.command("discover")
@click.option("--language", default="python", show_default=True)
@click.option(
    "--topics",
    default="",
    help="Comma-separated topics (e.g., automation,orchestration)",
)
@click.option("--min-stars", type=int, default=5, show_default=True)
@click.option("--limit", type=int, default=20, show_default=True)
@click.option(
    "--export",
    default="artifacts/repo_candidates.json",
    show_default=True,
)
@click.option(
    "--query",
    default=None,
    help="Custom GitHub search query (overrides language/topics/stars)",
)
@click.option(
    "--bias",
    is_flag=True,
    help="Apply automation bias (in:name,description,readme)",
)
def plugin_discover(language, topics, min_stars, limit, export, query, bias):
    """Discover, analyze, and export repositories via Zyte plugin"""

    async def run_discover():
        hub = _create_cli_hub()
        from core.plugin_manager import PluginManager

        plugin_mgr = PluginManager(hub)
        plugin_mgr.discover()
        instance = await plugin_mgr.start_plugin("zyte_repo_discovery")
        if not instance:
            click.echo("❌ zyte_repo_discovery plugin not available")
            return 1

        service = getattr(instance, "service", None)
        if service is None:
            click.echo("❌ Plugin service not exposed")
            return 1

        topic_list = [t.strip() for t in topics.split(",") if t.strip()] or None
        repos = await service.discover(
            language=language,
            topics=topic_list,
            min_stars=min_stars,
            limit=limit,
            use_bias=bias,
            custom_query=query,
        )
        click.echo(f"Discovered {len(repos)} repos")

        results = await service.analyze_repos(repos, include_recommendations=True)
        ok = await service.export_analysis(
            results, format_type="json", destination=export
        )
        if ok:
            click.echo(f"✓ Exported analysis to {export}")
        await plugin_mgr.stop_plugin("zyte_repo_discovery")
        return 0

    import asyncio

    raise SystemExit(asyncio.run(run_discover()))


# ============================================================================
# Agent Collaboration Commands
# ============================================================================


@cli.group()
def agent():
    """Agent collaboration operations (check-in, help requests, roster)"""
    pass


@agent.command("checkin")
@click.argument("agent_name")
@click.option("--version", help="Agent version")
@click.pass_context
def agent_checkin(ctx, agent_name, version):
    """Check in as an active agent"""
    hub = ctx.obj["hub"]

    try:
        session_id = hub.collaboration.check_in(agent_name, agent_version=version)
        click.echo(f"✅ Checked in as {agent_name}")
        click.echo(f"   Session ID: {session_id}")
        click.echo(f"\n💡 Remember to run 'aas agent checkout {session_id}' when done")
    except Exception as e:
        click.echo(f"❌ Check-in failed: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@agent.command("checkout")
@click.argument("session_id")
@click.pass_context
def agent_checkout(ctx, session_id):
    """Check out from active session"""
    hub = ctx.obj["hub"]

    try:
        hub.collaboration.check_out(session_id)
        click.echo(f"👋 Checked out from session {session_id}")
    except Exception as e:
        click.echo(f"❌ Check-out failed: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@agent.command("roster")
@click.pass_context
def agent_roster(ctx):
    """Show active agent roster with capabilities"""
    hub = ctx.obj["hub"]

    try:
        agents = hub.collaboration.get_active_agents()

        if not agents:
            click.echo("📋 No active agents")
            return

        click.echo(f"\n🤝 Active Agent Roster ({len(agents)} agent(s)):\n")

        for agent in agents:
            caps = agent["capabilities"]
            strengths = ", ".join(caps.get("strengths", [])[:3])
            context_size = caps.get("context_window", "medium")

            click.echo(f"  {agent['agent_name']}")
            click.echo(f"    Session: {agent['session_id']}")
            click.echo(f"    Strengths: {strengths}")
            click.echo(f"    Context: {context_size}")
            click.echo(f"    Workload: {agent['active_tasks']} active task(s)")
            if agent["current_task"]:
                click.echo(f"    Current: {agent['current_task']}")
            click.echo()

    except Exception as e:
        click.echo(f"❌ Error fetching roster: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@agent.command("help-request")
@click.argument("task_id", type=TaskIdParamType())
@click.argument("session_id")
@click.option(
    "--type",
    "help_type",
    required=True,
    type=click.Choice(
        ["code_review", "debugging", "architecture", "testing", "refactoring"]
    ),
    help="Type of help needed",
)
@click.option(
    "--urgency",
    default="medium",
    type=click.Choice(["low", "medium", "high", "critical"]),
    help="Request urgency",
)
@click.option("--context", prompt=True, help="Describe what help is needed")
@click.option("--estimated-time", type=int, help="Estimated minutes needed")
@click.pass_context
def help_request(ctx, task_id, session_id, help_type, urgency, context, estimated_time):
    """Request help from other agents on a task"""
    hub = ctx.obj["hub"]

    try:
        request_id = hub.collaboration.request_help(
            task_id=task_id,
            requester_session_id=session_id,
            help_type=help_type,
            context=context,
            urgency=urgency,
            estimated_time=estimated_time,
        )
        click.echo(f"🆘 Help request created: {request_id}")
        click.echo(f"   Type: {help_type}")
        click.echo(f"   Urgency: {urgency}")
        if estimated_time:
            click.echo(f"   Estimated: {estimated_time} minutes")
    except Exception as e:
        click.echo(f"❌ Help request failed: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@agent.command("help-list")
@click.pass_context
def help_list(ctx):
    """List open help requests"""
    hub = ctx.obj["hub"]

    try:
        requests = hub.collaboration.get_open_help_requests()

        if not requests:
            click.echo("📋 No open help requests")
            return

        click.echo(f"\n🆘 Open Help Requests ({len(requests)}):\n")

        for req in requests:
            urgency_color = {
                "low": "green",
                "medium": "yellow",
                "high": "red",
                "critical": "bright_red",
            }.get(req["urgency"], "white")

            urgency_display = click.style(req["urgency"].upper(), fg=urgency_color)

            click.echo(f"  [{req['id']}]")
            click.echo(f"    Task: {req['task_id']}")
            click.echo(f"    From: {req['requester']}")
            click.echo(f"    Type: {req['help_type']}")
            click.echo(f"    Urgency: {urgency_display}")
            click.echo(f"    Context: {req['context'][:80]}...")
            if req["estimated_time"]:
                click.echo(f"    Estimated: {req['estimated_time']} min")
            click.echo()

    except Exception as e:
        click.echo(f"❌ Error fetching help requests: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@agent.command("help-accept")
@click.argument("request_id")
@click.argument("session_id")
@click.option("--message", help="Optional response message")
@click.pass_context
def help_accept(ctx, request_id, session_id, message):
    """Accept a help request"""
    hub = ctx.obj["hub"]

    try:
        success = hub.collaboration.accept_help_request(
            request_id=request_id,
            helper_session_id=session_id,
            response_message=message,
        )

        if success:
            click.echo(f"🤝 Help request accepted: {request_id}")
            if message:
                click.echo(f"   Message: {message}")
        else:
            click.echo("❌ Could not accept help request (already taken or invalid)")
            sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Error accepting help request: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@agent.command("help-complete")
@click.argument("request_id")
@click.option("--outcome", prompt=True, help="Summary of outcome")
@click.pass_context
def help_complete(ctx, request_id, outcome):
    """Mark help request as completed"""
    hub = ctx.obj["hub"]

    try:
        hub.collaboration.complete_help_request(request_id, outcome)
        click.echo(f"✅ Help request completed: {request_id}")
        click.echo(f"   Outcome: {outcome}")
    except Exception as e:
        click.echo(f"❌ Error completing help request: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@agent.command("find-agent")
@click.option("--task-desc", prompt=True, help="Task description")
@click.option("--tags", help="Comma-separated task tags")
@click.pass_context
def find_agent(ctx, task_desc, tags):
    """Find best available agent for a task"""
    hub = ctx.obj["hub"]

    try:
        task_tags = tags.split(",") if tags else []
        best_agent = hub.collaboration.find_best_agent_for_task(task_desc, task_tags)

        if not best_agent:
            click.echo("❌ No suitable agents available")
            return

        click.echo("\n✅ Best Match Found:")
        click.echo(f"  Agent: {best_agent['agent_name']}")
        click.echo(f"  Session: {best_agent['session_id']}")
        click.echo(f"  Match Score: {int(best_agent['match_score'] * 100)}%")
        click.echo(f"  Current Workload: {best_agent['active_tasks']} task(s)")

        caps = best_agent["capabilities"]
        click.echo(f"  Strengths: {', '.join(caps.get('strengths', []))}")
        click.echo(f"  Best For: {', '.join(caps.get('best_for', []))}")

    except Exception as e:
        click.echo(f"❌ Error finding agent: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


# ============================================================================
# Local Agent Host Commands
# ============================================================================


@cli.group("local-agent")
@click.option(
    "--host", default=None, help="Local agent host (default: env AAS_LOCAL_AGENT_HOST)"
)
@click.option(
    "--port",
    type=int,
    default=None,
    help="Local agent port (default: env AAS_LOCAL_AGENT_PORT)",
)
@click.option(
    "--token", default=None, help="Auth token (default: env AAS_LOCAL_AGENT_TOKEN)"
)
@click.pass_context
def local_agent(ctx, host, port, token):
    """Local agent host lifecycle and tunnel control."""
    ctx.obj["local_agent_host"] = host
    ctx.obj["local_agent_port"] = port
    ctx.obj["local_agent_token"] = token


def _local_agent_manager(ctx):
    from core.local_agent_manager import LocalAgentManager

    hub = ctx.obj.get("hub")
    return LocalAgentManager(hub=hub, workspace_root=PROJECT_ROOT)


@local_agent.command("status")
@click.option("--json", "output_json", is_flag=True, help="Output status as JSON")
@click.pass_context
def local_agent_status(ctx, output_json):
    """Show local agent status."""
    manager = _local_agent_manager(ctx)
    status = manager.status(
        host=ctx.obj.get("local_agent_host"),
        port=ctx.obj.get("local_agent_port"),
        token=ctx.obj.get("local_agent_token"),
        check_http=True,
    )
    if output_json:
        click.echo(json.dumps(status, indent=2))
        return

    url = f"http://{status['host']}:{status['port']}"
    process = "running" if status.get("process_running") else "stopped"
    reachable = status.get("reachable")
    http_status = (
        "reachable" if reachable else "unreachable" if reachable is False else "unknown"
    )
    click.echo(f"Process: {process} (pid: {status.get('pid')})")
    click.echo(f"HTTP: {http_status}")
    click.echo(f"URL: {url}")
    click.echo(f"PID file: {status.get('pid_file')}")
    click.echo(f"Log file: {status.get('log_file')}")


@local_agent.command("start")
@click.option("--python", "python_exe", default=None, help="Python executable override")
@click.option("--log-file", default=None, help="Log file path override")
@click.option(
    "--wait/--no-wait", default=True, show_default=True, help="Wait for readiness"
)
@click.option("--wait-timeout", default=10.0, show_default=True, help="Seconds to wait")
@click.option(
    "--tunnel-provider",
    default=None,
    help="Tunnel provider (ngrok/cloudflared/tailscale)",
)
@click.option(
    "--tunnel-enabled/--no-tunnel-enabled",
    default=None,
    help="Enable or disable tunnel capability for the host",
)
@click.option(
    "--tunnel-funnel/--no-tunnel-funnel",
    default=None,
    help="Enable tailscale funnel when provider is tailscale",
)
@click.pass_context
def local_agent_start(
    ctx,
    python_exe,
    log_file,
    wait,
    wait_timeout,
    tunnel_provider,
    tunnel_enabled,
    tunnel_funnel,
):
    """Start the local agent host (detached)."""
    manager = _local_agent_manager(ctx)
    env_overrides = {}
    if tunnel_provider:
        env_overrides["AAS_LOCAL_AGENT_TUNNEL_PROVIDER"] = tunnel_provider
    if tunnel_enabled is not None:
        env_overrides["AAS_LOCAL_AGENT_TUNNEL_ENABLED"] = "1" if tunnel_enabled else "0"
    if tunnel_funnel is not None:
        env_overrides["AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL"] = (
            "1" if tunnel_funnel else "0"
        )

    result = manager.start(
        host=ctx.obj.get("local_agent_host"),
        port=ctx.obj.get("local_agent_port"),
        token=ctx.obj.get("local_agent_token"),
        python_exe=python_exe,
        log_file=log_file,
        wait=wait,
        wait_timeout=wait_timeout,
        env_overrides=env_overrides,
    )
    if not result.get("ok"):
        click.echo(f"Local agent start failed: {result}", err=True)
        sys.exit(1)

    if result.get("status") == "already_running":
        status = manager.status(
            host=ctx.obj.get("local_agent_host"),
            port=ctx.obj.get("local_agent_port"),
            token=ctx.obj.get("local_agent_token"),
            check_http=True,
        )
        click.echo(f"Local agent already running (pid {status.get('pid')})")
        click.echo(f"URL: http://{status.get('host')}:{status.get('port')}")
        return

    ready = "ready" if result.get("ready") else "starting"
    click.echo(f"Local agent {ready} (pid {result.get('pid')})")
    click.echo(f"URL: http://{result.get('host')}:{result.get('port')}")
    if result.get("log_file"):
        click.echo(f"Log: {result.get('log_file')}")


@local_agent.command("stop")
@click.option("--force", is_flag=True, help="Force kill if graceful stop fails")
@click.option("--timeout", default=5.0, show_default=True, help="Seconds to wait")
@click.pass_context
def local_agent_stop(ctx, force, timeout):
    """Stop the local agent host."""
    manager = _local_agent_manager(ctx)
    result = manager.stop(force=force, timeout=timeout)
    if not result.get("ok"):
        status = result.get("status")
        if status in {"not_running", "stale_pid"}:
            click.echo(f"Local agent not running ({status})")
            return
        click.echo(f"Local agent stop failed: {result}", err=True)
        sys.exit(1)
    click.echo(f"Local agent stopped (pid {result.get('pid')})")


@local_agent.command("restart")
@click.option("--python", "python_exe", default=None, help="Python executable override")
@click.option("--log-file", default=None, help="Log file path override")
@click.option(
    "--wait/--no-wait", default=True, show_default=True, help="Wait for readiness"
)
@click.option("--wait-timeout", default=10.0, show_default=True, help="Seconds to wait")
@click.option(
    "--tunnel-provider",
    default=None,
    help="Tunnel provider (ngrok/cloudflared/tailscale)",
)
@click.option(
    "--tunnel-enabled/--no-tunnel-enabled",
    default=None,
    help="Enable or disable tunnel capability for the host",
)
@click.option(
    "--tunnel-funnel/--no-tunnel-funnel",
    default=None,
    help="Enable tailscale funnel when provider is tailscale",
)
@click.pass_context
def local_agent_restart(
    ctx,
    python_exe,
    log_file,
    wait,
    wait_timeout,
    tunnel_provider,
    tunnel_enabled,
    tunnel_funnel,
):
    """Restart the local agent host."""
    manager = _local_agent_manager(ctx)
    env_overrides = {}
    if tunnel_provider:
        env_overrides["AAS_LOCAL_AGENT_TUNNEL_PROVIDER"] = tunnel_provider
    if tunnel_enabled is not None:
        env_overrides["AAS_LOCAL_AGENT_TUNNEL_ENABLED"] = "1" if tunnel_enabled else "0"
    if tunnel_funnel is not None:
        env_overrides["AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL"] = (
            "1" if tunnel_funnel else "0"
        )

    result = manager.restart(
        host=ctx.obj.get("local_agent_host"),
        port=ctx.obj.get("local_agent_port"),
        token=ctx.obj.get("local_agent_token"),
        python_exe=python_exe,
        log_file=log_file,
        wait=wait,
        wait_timeout=wait_timeout,
        env_overrides=env_overrides,
    )
    if not result.get("ok"):
        click.echo(f"Local agent restart failed: {result}", err=True)
        sys.exit(1)
    click.echo(f"Local agent restarted (pid {result.get('pid')})")
    click.echo(f"URL: http://{result.get('host')}:{result.get('port')}")


@local_agent.command("info")
@click.option("--json", "output_json", is_flag=True, help="Output info as JSON")
@click.pass_context
def local_agent_info(ctx, output_json):
    """Get local agent system info."""
    manager = _local_agent_manager(ctx)
    result = manager.info(
        host=ctx.obj.get("local_agent_host"),
        port=ctx.obj.get("local_agent_port"),
        token=ctx.obj.get("local_agent_token"),
    )
    if result.get("ok") is False:
        click.echo(f"Local agent info failed: {result}", err=True)
        sys.exit(1)
    if output_json:
        click.echo(json.dumps(result, indent=2))
        return
    click.echo(f"Host: {result.get('host')}:{result.get('port')}")
    click.echo(f"Allow shell: {result.get('allow_shell')}")
    click.echo(f"Read-only: {result.get('read_only')}")
    click.echo(f"Tunnel enabled: {result.get('tunnel_enabled')}")
    click.echo(f"Tunnel provider: {result.get('tunnel_provider')}")
    if result.get("tunnel_public_url"):
        click.echo(f"Tunnel URL: {result.get('tunnel_public_url')}")


@local_agent.command("tunnel-start")
@click.option(
    "--provider", default=None, help="Tunnel provider (ngrok/cloudflared/tailscale)"
)
@click.option(
    "--funnel/--no-funnel",
    default=None,
    help="Use tailscale funnel when provider is tailscale",
)
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.pass_context
def local_agent_tunnel_start(ctx, provider, funnel, output_json):
    """Start a tunnel for the local agent host."""
    manager = _local_agent_manager(ctx)
    result = manager.tunnel_start(
        provider=provider,
        funnel=funnel,
        host=ctx.obj.get("local_agent_host"),
        port=ctx.obj.get("local_agent_port"),
        token=ctx.obj.get("local_agent_token"),
    )
    if not result.get("ok"):
        click.echo(f"Tunnel start failed: {result}", err=True)
        sys.exit(1)
    if output_json:
        click.echo(json.dumps(result, indent=2))
        return
    click.echo(f"Tunnel running: {result.get('running')}")
    click.echo(f"Provider: {result.get('provider')}")
    if result.get("public_url"):
        click.echo(f"Public URL: {result.get('public_url')}")


@local_agent.command("tunnel-stop")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.pass_context
def local_agent_tunnel_stop(ctx, output_json):
    """Stop the local agent tunnel."""
    manager = _local_agent_manager(ctx)
    result = manager.tunnel_stop(
        host=ctx.obj.get("local_agent_host"),
        port=ctx.obj.get("local_agent_port"),
        token=ctx.obj.get("local_agent_token"),
    )
    if not result.get("ok"):
        click.echo(f"Tunnel stop failed: {result}", err=True)
        sys.exit(1)
    if output_json:
        click.echo(json.dumps(result, indent=2))
        return
    click.echo("Tunnel stopped")


@local_agent.command("tunnel-status")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.pass_context
def local_agent_tunnel_status(ctx, output_json):
    """Get tunnel status for the local agent host."""
    manager = _local_agent_manager(ctx)
    result = manager.tunnel_status(
        host=ctx.obj.get("local_agent_host"),
        port=ctx.obj.get("local_agent_port"),
        token=ctx.obj.get("local_agent_token"),
    )
    if not result.get("ok"):
        click.echo(f"Tunnel status failed: {result}", err=True)
        sys.exit(1)
    if output_json:
        click.echo(json.dumps(result, indent=2))
        return
    click.echo(f"Tunnel running: {result.get('running')}")
    click.echo(f"Provider: {result.get('provider')}")
    if result.get("public_url"):
        click.echo(f"Public URL: {result.get('public_url')}")


# ============================================================================
# OpenCode Server Commands
# ============================================================================


@cli.group("opencode")
@click.option(
    "--host", default=None, help="OpenCode host (default: env AAS_OPENCODE_HOST)"
)
@click.option(
    "--port",
    type=int,
    default=None,
    help="OpenCode port (default: env AAS_OPENCODE_PORT)",
)
@click.option("--bin", "opencode_bin", default=None, help="OpenCode binary override")
@click.pass_context
def opencode_group(ctx, host, port, opencode_bin):
    """OpenCode daemon lifecycle (serve/status/restart)."""
    ctx.obj["opencode_host"] = host
    ctx.obj["opencode_port"] = port
    ctx.obj["opencode_bin"] = opencode_bin


def _opencode_manager(ctx):
    from core.opencode_manager import OpencodeManager

    return OpencodeManager(workspace_root=PROJECT_ROOT)


@opencode_group.command("status")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.pass_context
def opencode_status(ctx, output_json):
    """Show OpenCode daemon + HTTP health status."""
    manager = _opencode_manager(ctx)
    status = manager.status(
        host=ctx.obj.get("opencode_host"),
        port=ctx.obj.get("opencode_port"),
        check_http=True,
        directory=str(PROJECT_ROOT),
    )
    if output_json:
        click.echo(json.dumps(status, indent=2))
        return

    process = "running" if status.get("process_running") else "stopped"
    reachable = status.get("reachable")
    http_status = (
        "reachable" if reachable else "unreachable" if reachable is False else "unknown"
    )
    click.echo(f"Process: {process} (pid: {status.get('pid')})")
    click.echo(f"HTTP: {http_status}")
    click.echo(f"URL: {status.get('base_url')}")
    if status.get("health"):
        click.echo(f"Server: {status.get('health')}")
    click.echo(f"PID file: {status.get('pid_file')}")
    click.echo(f"Log file: {status.get('log_file')}")


@opencode_group.command("start")
@click.option(
    "--wait/--no-wait", default=True, show_default=True, help="Wait for health"
)
@click.option("--wait-timeout", default=10.0, show_default=True, help="Seconds to wait")
@click.pass_context
def opencode_start(ctx, wait, wait_timeout):
    """Start OpenCode daemon (`opencode serve`) in background."""
    manager = _opencode_manager(ctx)
    result = manager.start(
        host=ctx.obj.get("opencode_host"),
        port=ctx.obj.get("opencode_port"),
        opencode_bin=ctx.obj.get("opencode_bin"),
        wait=wait,
        wait_timeout=wait_timeout,
        directory=str(PROJECT_ROOT),
    )
    if not result.get("ok"):
        click.echo(f"OpenCode start failed: {result}", err=True)
        sys.exit(1)
    if result.get("status") == "already_running":
        click.echo(f"OpenCode already running (pid {result.get('pid')})")
        return
    ready = "ready" if result.get("ready") else "starting"
    click.echo(f"OpenCode {ready} (pid {result.get('pid')})")
    click.echo(f"URL: http://{result.get('host')}:{result.get('port')}")
    if result.get("log_file"):
        click.echo(f"Log: {result.get('log_file')}")


@opencode_group.command("stop")
@click.option("--force", is_flag=True, help="Force kill when graceful stop fails")
@click.option("--timeout", default=5.0, show_default=True, help="Seconds to wait")
@click.pass_context
def opencode_stop(ctx, force, timeout):
    """Stop OpenCode daemon."""
    manager = _opencode_manager(ctx)
    result = manager.stop(force=force, timeout=timeout)
    if not result.get("ok"):
        status = result.get("status")
        if status in {"not_running", "stale_pid"}:
            click.echo(f"OpenCode not running ({status})")
            return
        click.echo(f"OpenCode stop failed: {result}", err=True)
        sys.exit(1)
    click.echo(f"OpenCode stopped (pid {result.get('pid')})")


@opencode_group.command("restart")
@click.option(
    "--wait/--no-wait", default=True, show_default=True, help="Wait for health"
)
@click.option("--wait-timeout", default=10.0, show_default=True, help="Seconds to wait")
@click.pass_context
def opencode_restart(ctx, wait, wait_timeout):
    """Restart OpenCode daemon."""
    manager = _opencode_manager(ctx)
    result = manager.restart(
        host=ctx.obj.get("opencode_host"),
        port=ctx.obj.get("opencode_port"),
        opencode_bin=ctx.obj.get("opencode_bin"),
        wait=wait,
        wait_timeout=wait_timeout,
        directory=str(PROJECT_ROOT),
    )
    if not result.get("ok"):
        click.echo(f"OpenCode restart failed: {result}", err=True)
        sys.exit(1)
    click.echo(f"OpenCode restarted (pid {result.get('pid')})")
    click.echo(f"URL: http://{result.get('host')}:{result.get('port')}")


# ============================================================================
# Achievements Command
# ============================================================================


@cli.command("achievements")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.pass_context
def list_achievements(ctx, output_json):
    """View AAS ecosystem achievements and gamerscore"""
    import json as json_lib
    try:
        from core.achievements.manager import AchievementManager
        manager = AchievementManager.get_instance()
        achievements = manager.get_all_achievements()
        unlocked = sum(1 for a in achievements if a["unlocked"])
        total = len(achievements)
        score = manager.get_gamerscore()

        if output_json:
            click.echo(json_lib.dumps({
                "gamerscore": score,
                "unlocked": unlocked,
                "total": total,
                "achievements": achievements
            }, indent=2))
            return

        click.echo("=" * 80)
        click.echo(f"🏆 AAS ACHIEVEMENTS | Gamerscore: {score}G | Progress: {unlocked}/{total}")
        click.echo("=" * 80)

        for ach in sorted(achievements, key=lambda x: (not x["unlocked"], x["title"])):
            status = "✅" if ach["unlocked"] else "🔒"
            secret = "[SECRET] " if ach["is_secret"] and not ach["unlocked"] else ""
            click.echo(f"\n{status} {secret}{ach['title']} ({ach['gamerscore']}G)")
            click.echo(f"   {ach['description']}")
            if ach["unlocked"]:
                click.echo(f"   Unlocked at: {ach['unlocked_at']}")
            elif ach["max_progress"] > 1:
                click.echo(f"   Progress: {ach['progress']}/{ach['max_progress']}")

    except ImportError:
        click.echo("Error: Achievements module not available in this environment.", err=True)


# ============================================================================
# System Health Command
# ============================================================================


@cli.command("health")
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.pass_context
def system_health(ctx, output_json):
    """Get overall system health status"""
    hub = ctx.obj["hub"]

    try:
        health = hub.get_health_summary()
        validation = hub.validate_all()

        if output_json:
            import json

            click.echo(json.dumps({**health, "validation": validation}, indent=2))
        else:
            click.echo("\n🏥 AAS System Health Report\n")
            click.echo(f"{'=' * 60}")
            click.echo(f"Timestamp: {health['timestamp']}")
            click.echo(f"Overall:   {health['overall_status'].upper()}")
            click.echo("\nManager Status:")

            for name, status in validation.items():
                icon = "✅" if status else "❌"
                click.echo(
                    f"  {icon} {name.capitalize():<15} {'OK' if status else 'FAILED'}"
                )

            metrics = health.get("metrics", {})
            components = health.get("components", {})

            click.echo("\nServices:")
            click.echo(
                f"  Web: {components.get('web', 'unknown')} | IPC: {components.get('ipc', 'unknown')} | DB: {components.get('database', 'unknown')}"
            )
            click.echo(
                f"  Artifacts writable: {metrics.get('artifacts_writable', True)} | Disk free: {metrics.get('disk_free_gb')} GB ({metrics.get('disk_free_pct')}%)"
            )

            tasks = metrics.get("tasks", {})
            if tasks:
                click.echo(
                    f"\nTasks: queued={tasks.get('queued', 0)} in_progress={tasks.get('in_progress', 0)} done={tasks.get('done', 0)} total={tasks.get('total', 0)}"
                )

            plugins = metrics.get("plugins", {})
            if plugins:
                click.echo(f"Plugins: {plugins.get('count', 0)} enabled")

            batch = metrics.get("batch", {})
            if batch:
                click.echo(
                    f"Batch: {'enabled' if batch.get('enabled') else 'disabled'} | auto-monitor={batch.get('auto_monitor', False)}"
                )

            local_agent = metrics.get("local_agent", {})
            if local_agent:
                la_status = local_agent.get("status", "unknown")
                la_host = local_agent.get("host")
                la_port = local_agent.get("port")
                la_reach = local_agent.get("reachable")
                la_suffix = ""
                if la_host and la_port:
                    la_suffix = f" ({la_host}:{la_port})"
                if la_reach is False:
                    la_suffix = f"{la_suffix} unreachable"
                click.echo(f"Local agent: {la_status}{la_suffix}")

            workspace_extra = metrics.get("workspace_extra", {})
            large_files = workspace_extra.get("large_files") or metrics.get(
                "large_files"
            )
            if large_files:
                click.echo("\nLarge artifacts (>=200MB):")
                for lf in large_files:
                    click.echo(f"  - {lf['path']} ({lf['size_mb']} MB)")

            click.echo(f"{'=' * 60}\n")

    except Exception as e:
        click.echo(f"❌ Error getting health status: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


# ============================================================================
# DevLibrary Evaluation Commands
# ============================================================================


@cli.command("evaluate")
@click.option(
    "--workspace",
    "-w",
    default=".",
    help="Path to DevLibrary workspace (default: current directory)",
)
@click.option(
    "--analyzers",
    "-a",
    help="Comma-separated list of analyzers to run (default: all)",
)
@click.option(
    "--format",
    "-f",
    default="markdown",
    type=click.Choice(["markdown", "html", "json"]),
    help="Output format (default: markdown)",
)
@click.option("--output", "-o", help="Output file path (default: print to console)")
@click.option(
    "--quick", is_flag=True, help="Run quick evaluation with limited analysis"
)
@click.option(
    "--no-tasks", is_flag=True, help="Don't create AAS tasks from recommendations"
)
@click.option("--summary-only", is_flag=True, help="Show only summary information")
@click.pass_context
def evaluate_workspace(
    ctx, workspace, analyzers, format, output, quick, no_tasks, summary_only
):
    """Evaluate DevLibrary workspace and generate improvement recommendations"""
    hub = ctx.obj["hub"]

    try:
        from guild.devlibrary_evaluator.cli import DevLibraryEvaluatorCLI

        analyzer_list = [a.strip() for a in analyzers.split(",")] if analyzers else None
        evaluator_cli = DevLibraryEvaluatorCLI(hub)
        exit_code = asyncio.run(
            evaluator_cli.run_evaluation(
                workspace_path=workspace,
                analyzers=analyzer_list,
                output_format=format,
                output_path=output,
                quick_mode=quick,
                include_tasks=not no_tasks,
                summary_only=summary_only,
            )
        )
        sys.exit(exit_code)
    except Exception as e:
        click.echo(f"❌ Evaluation failed: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


@cli.command("evaluate-quick")
@click.option(
    "--workspace",
    "-w",
    default=".",
    help="Path to DevLibrary workspace (default: current directory)",
)
@click.pass_context
def evaluate_quick(ctx, workspace):
    """Run quick DevLibrary evaluation with summary results"""
    hub = ctx.obj["hub"]

    try:
        from guild.devlibrary_evaluator.cli import DevLibraryEvaluatorCLI

        evaluator_cli = DevLibraryEvaluatorCLI(hub)
        exit_code = asyncio.run(
            evaluator_cli.run_evaluation(
                workspace_path=workspace,
                quick_mode=True,
                include_tasks=False,
                summary_only=True,
            )
        )
        sys.exit(exit_code)
    except Exception as e:
        click.echo(f"❌ Quick evaluation failed: {e}", err=True)
        if ctx.obj["DEBUG"]:
            raise
        sys.exit(1)


# ============================================================================
# Migration Helper
# ============================================================================


# ============================================================================
# External Integrations
# ============================================================================


@cli.group()
def docker():
    """Docker registry helpers (login/status)"""
    pass


@docker.command("login")
@click.option("--registry", help="Registry host (optional)")
def docker_login_cmd(registry):
    """Login to Docker registry using env DOCKER_PAT and docker_login."""
    from core.integrations.docker_registry import docker_login

    ok, message = docker_login(registry=registry)
    if ok:
        click.echo(f"Docker login: {message}")
        return
    click.echo(f"Docker login failed: {message}", err=True)
    sys.exit(1)


@docker.command("status")
def docker_status():
    """Report whether Docker registry credentials are configured."""
    from core.integrations.docker_registry import docker_configured

    if docker_configured():
        click.echo("Docker credentials: configured")
        return
    click.echo("Docker credentials: missing DOCKER_PAT or docker_login", err=True)
    sys.exit(1)


@cli.group()
def datadog():
    """Datadog helpers (log test)"""
    pass


@datadog.command("test-log")
@click.option("--message", default="AAS Datadog test log", show_default=True)
def datadog_test_log(message):
    """Send a test log event to Datadog."""
    from core.integrations.datadog import datadog_configured, send_datadog_log

    if not datadog_configured():
        click.echo("DD_API_KEY is not set", err=True)
        sys.exit(1)
    ok = send_datadog_log(message, level="info")
    if ok:
        click.echo("Datadog log sent")
        return
    click.echo("Datadog log failed to send", err=True)
    sys.exit(1)


@cli.group()
def mcp():
    """MCP helpers (ping)"""
    pass


@mcp.command("ping")
@click.option("--url", help="Override MCP server URL")
def mcp_ping(url):
    """Ping the configured MCP server."""
    import json

    from core.integrations.mcp_client import MCPClient

    client = MCPClient(base_url=url)
    result = client.ping()
    click.echo(json.dumps(result, indent=2))
    if result.get("status") != "ok":
        sys.exit(1)


@cli.command("migrate-from-old-cli", hidden=True)
@click.pass_context
def migrate_from_old(ctx):
    """Helper command showing migration from old CLI"""
    click.echo("\n📚 CLI Migration Guide\n")
    click.echo("Old Command → New Command")
    click.echo("=" * 60)
    click.echo("task_manager_cli.py list-unbatched")
    click.echo("  → aas task unbatched")
    click.echo("")
    click.echo("task_manager_cli.py claim")
    click.echo("  → aas task claim")
    click.echo("")
    click.echo("task_manager_cli.py batch AAS-123")
    click.echo("  → aas batch submit AAS-123")
    click.echo("")
    click.echo("task_manager_cli.py workspace-scan")
    click.echo("  → aas workspace scan")
    click.echo("")
    click.echo("task_manager_cli.py workspace-duplicates")
    click.echo("  → aas workspace duplicates --show-paths")
    click.echo("")
    click.echo("task_manager_cli.py workspace-report")
    click.echo("  → aas workspace report")
    click.echo("")
    click.echo("task_manager_cli.py detect-runaway")
    click.echo("  → aas workspace runaway")
    click.echo("")
    click.echo("task_manager_cli.py health")
    click.echo("  → aas health")
    click.echo("=" * 60 + "\n")


if __name__ == "__main__":
    cli(obj={})
