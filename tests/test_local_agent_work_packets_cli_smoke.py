import os
import subprocess
import sys


def test_local_agent_cli_imports_with_work_packet_commands():
    env = dict(os.environ)
    cmd = [
        sys.executable,
        "-c",
        "import plugins.local_agent_host.cli as c; print('ok')",
    ]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    assert proc.returncode == 0
    assert "ok" in (proc.stdout or "")


def test_local_agent_cli_help_includes_work_packet_delegate_runtime_auto():
    env = dict(os.environ)
    proc = subprocess.run(
        [sys.executable, "-m", "plugins.local_agent_host.cli", "--help"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0

    proc2 = subprocess.run(
        [
            sys.executable,
            "-m",
            "plugins.local_agent_host.cli",
            "work-packet-delegate-runtime-auto",
            "--help",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc2.returncode == 0


def test_local_agent_cli_help_includes_work_packet_init():
    env = dict(os.environ)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "plugins.local_agent_host.cli",
            "work-packet-init",
            "--help",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0


def test_local_agent_cli_help_includes_work_packet_init_server():
    env = dict(os.environ)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "plugins.local_agent_host.cli",
            "work-packet-init-server",
            "--help",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0


def test_local_agent_cli_help_includes_work_packet_presets():
    env = dict(os.environ)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "plugins.local_agent_host.cli",
            "work-packet-presets",
            "--help",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0


def test_local_agent_cli_help_includes_work_packet_preset():
    env = dict(os.environ)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "plugins.local_agent_host.cli",
            "work-packet-preset",
            "--help",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0


def test_local_agent_cli_help_includes_work_packet_init_fallback():
    env = dict(os.environ)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "plugins.local_agent_host.cli",
            "work-packet-init",
            "--help",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
