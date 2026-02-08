import json
import socket
import sys
import tempfile
import time
import urllib.request
from pathlib import Path


def _free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    _, port = sock.getsockname()
    sock.close()
    return int(port)


def _http_get_json(url: str, timeout: float = 1.0):
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def test_inference_stub_server_models_endpoint():
    from plugins.local_agent_host.runtime_units import (
        RuntimeUnitRunner,
        RuntimeUnitSpec,
    )

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_root = Path(__file__).resolve().parents[1]
        runner = RuntimeUnitRunner(base_dir=Path(temp_dir))
        spec = RuntimeUnitSpec(
            unit_id="inference.stub",
            command=sys.executable,
            args=[
                "-m",
                "plugins.local_agent_host.inference_stub_server",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--model-id",
                "stub-model",
            ],
            cwd=str(repo_root),
            env={"PYTHONPATH": str(repo_root)},
            kill_tree=True,
            job_object=True,
            capture_logs=False,
        )
        runner.run(spec)
        try:
            deadline = time.time() + 8
            ok = False
            last_exc = None
            while time.time() < deadline:
                try:
                    payload = _http_get_json(base_url + "/health", timeout=0.5)
                    if payload.get("status") == "ok":
                        ok = True
                        break
                except Exception as exc:
                    last_exc = exc
                    time.sleep(0.1)

            if not ok:
                stderr_path = Path(temp_dir) / "inference.stub" / "stderr.log"
                stderr_tail = ""
                if stderr_path.exists():
                    try:
                        data = stderr_path.read_bytes()
                        stderr_tail = data[-4000:].decode("utf-8", errors="replace")
                    except Exception:
                        stderr_tail = "<unavailable>"
                raise AssertionError(
                    "stub server did not become healthy"
                    + (f"; last_exc={last_exc}" if last_exc else "")
                    + (f"\n--- stderr tail ---\n{stderr_tail}" if stderr_tail else "")
                )

            models = _http_get_json(base_url + "/v1/models", timeout=1.0)
            assert models.get("object") == "list"
            data = models.get("data") or []
            assert any(item.get("id") == "stub-model" for item in data)
        finally:
            runner.stop("inference.stub")
            # On Windows, give the OS a moment to release file handles.
            deadline = time.time() + 5
            while time.time() < deadline:
                st = runner.status("inference.stub")
                if st.state != "running":
                    break
                time.sleep(0.1)
