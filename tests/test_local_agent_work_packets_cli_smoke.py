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
