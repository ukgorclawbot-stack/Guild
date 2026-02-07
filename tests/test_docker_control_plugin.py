from plugins.docker_control.plugin import DockerControlPlugin


def test_docker_local_agent_exit_code_mapping():
    plugin = DockerControlPlugin()

    def fake_request(*_, **__):
        return True, {"exit_code": 0, "stdout": "ok", "stderr": ""}

    plugin._local_agent_request = fake_request
    result = plugin._run_docker_local_agent(["version"], {}, 5)
    assert result["ok"] is True
    assert result["returncode"] == 0


def test_docker_ps_parses_json_lines():
    plugin = DockerControlPlugin()

    def fake_run(*_, **__):
        return {
            "ok": True,
            "stdout": '{"ID":"1"}\n{"ID":"2"}\n',
            "stderr": "",
            "returncode": 0,
            "command": ["docker", "ps"],
        }

    plugin._run_docker = fake_run
    result = plugin.ps({})
    assert result["ok"] is True
    assert result["result"]["parsed"] == [{"ID": "1"}, {"ID": "2"}]


def test_docker_status_parses_json():
    plugin = DockerControlPlugin()

    def fake_run(*_, **__):
        return {
            "ok": True,
            "stdout": '{"Server":{"Version":"24.0.0"}}',
            "stderr": "",
            "returncode": 0,
            "command": ["docker", "version"],
        }

    plugin._run_docker = fake_run
    result = plugin.status({})
    assert result["ok"] is True
    assert result["result"]["parsed"]["Server"]["Version"] == "24.0.0"


def test_docker_images_parses_json_lines():
    plugin = DockerControlPlugin()

    def fake_run(*_, **__):
        return {
            "ok": True,
            "stdout": '{"Repository":"repo","Tag":"latest"}\n',
            "stderr": "",
            "returncode": 0,
            "command": ["docker", "images"],
        }

    plugin._run_docker = fake_run
    result = plugin.images({})
    assert result["ok"] is True
    assert result["result"]["parsed"][0]["Repository"] == "repo"


def test_docker_exec_requires_container():
    plugin = DockerControlPlugin()
    result = plugin.exec_command({"cmd": "echo hi"})
    assert result["ok"] is False
    assert result["error"] == "container required"
