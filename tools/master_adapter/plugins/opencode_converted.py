import json


def opencode_run(contract, log_file=None):
    import subprocess

    command = [
        "opencode",
        "run",
        "--agent",
        contract.get("agent", "build"),
        "--json",
        json.dumps(contract),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        if log_file:
            with open(log_file, "a") as log:
                log.write(f"OpenCode result:\n{result.stdout}\n")
        return True
    except Exception as e:
        if log_file:
            with open(log_file, "a") as log:
                log.write(f"OpenCode error: {e}\n")
        return False


def register_plugin():
    return "opencode", opencode_run
