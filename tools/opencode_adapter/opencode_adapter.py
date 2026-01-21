import subprocess
import json
import sys
import os
import time
import importlib.util
import shutil

try:
    import jsonschema
except ImportError:
    print("Please install jsonschema: pip install jsonschema", file=sys.stderr)
    sys.exit(1)

# Global metrics for tracking run time, success/failure rates, agent usage
metrics = {
    "total_runs": 0,
    "successful_runs": 0,
    "failed_runs": 0,
    "agent_usage": {},
    "total_run_time": 0.0,
}

SCHEMA_DIR = os.path.join(os.path.dirname(__file__), "../../contracts/schema")
SCHEMA_MAP = {
    "CommandBatch": "command-batch.v1.schema.json",
    "GameStateSnapshot": "snapshot.v1.schema.json",
    "HandoffEnvelope": "handoff-envelope.v1.schema.json",
    "HomeDeviceControl": "home-device-control.v1.schema.json",
}


def load_schema(schema_name):
    schema_file = SCHEMA_MAP.get(schema_name)
    if not schema_file:
        raise ValueError(f"Unknown schema: {schema_name}")
    schema_path = os.path.join(SCHEMA_DIR, schema_file)
    with open(schema_path, "r") as f:
        return json.load(f)


def validate_contract(contract):
    schema_name = contract.get("schemaName")
    if not schema_name:
        raise ValueError("Missing schemaName in contract")
    schema = load_schema(schema_name)
    jsonschema.validate(contract, schema)


def validate_contract_multi_version(contract):
    schema_name = contract.get("schemaName")
    schema_version = contract.get("schemaVersion", "1.0.0")
    if not schema_name:
        raise ValueError("Missing schemaName in contract")
    schema_template = SCHEMA_MAP.get(schema_name)
    if not schema_template:
        raise ValueError(f"Unknown schema: {schema_name}")
    # Try current version first, then fall back to older versions
    versions = ["1.0.0"]  # Add more versions as needed
    for version in versions:
        try:
            schema_file = schema_template.replace(
                "v1", f"v{version.split('.')[0]}"
            )
            schema_path = os.path.join(SCHEMA_DIR, schema_file)
            with open(schema_path, "r") as f:
                schema = json.load(f)
            jsonschema.validate(contract, schema)
            return
        except FileNotFoundError:
            continue
    raise ValueError(f"No valid schema found for {schema_name} v{schema_version}")


AGENT_PRIORITY = [
    "local",  # Local agents (Aider, Ollama, etc.)
    "copilot",  # GitHub Copilot
    "openai",  # OpenAI GPT-3/4
    "gemini",  # Google Gemini
    "opencode",  # OpenCode agent (fallback)
]

LOCAL_AGENT_BINARIES = {
    "aider": ["aider", "aider.exe"],
    "ollama": ["ollama", "ollama.exe"],
    "lm_studio": ["lmstudio", "lm-studio", "lmstudio.exe", "lm-studio.exe"],
}


def _detect_local_agents():
    detected = {}
    for agent, binaries in LOCAL_AGENT_BINARIES.items():
        for binary in binaries:
            path = shutil.which(binary)
            if path:
                detected[agent] = path
                break
    return detected


def agent_available(agent_name):
    # Health check stubs for each agent/model
    if agent_name == "local":
        print("[health] Checking local agent availability...")
        detected = _detect_local_agents()
        if detected:
            detected_list = ", ".join(sorted(detected.keys()))
            print(f"[health] Local agents detected: {detected_list}")
            return True
        print("[health] No local agent binaries found in PATH.")
        return False
    elif agent_name == "copilot":
        print("[health] Checking GitHub Copilot availability...")
        return True  # Simulate available
    elif agent_name == "openai":
        print("[health] Checking OpenAI availability...")
        return True  # Simulate available
    elif agent_name == "gemini":
        print("[health] Checking Gemini availability...")
        return True  # Simulate available
    elif agent_name == "opencode":
        print("[health] Checking OpenCode agent availability...")
        return True  # Simulate available
    else:
        print(f"[health] Unknown agent/model: {agent_name}", file=sys.stderr)
        return False


def load_plugins(plugin_dir="tools/opencode_adapter/plugins"):
    plugins = {}
    if os.path.exists(plugin_dir):
        for file in os.listdir(plugin_dir):
            if file.endswith(".py"):
                module_name = file[:-3]
                spec = importlib.util.spec_from_file_location(
                    module_name, os.path.join(plugin_dir, file)
                )
                if spec is None or spec.loader is None:
                    continue
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if hasattr(module, "register_agent"):
                    agent_name, agent_func = module.register_agent()
                    plugins[agent_name] = agent_func
    return plugins


plugins = load_plugins()


def run_agent(contract, agent_name, log_file=None):
    start_time = time.time()
    # Check plugins first
    if agent_name in plugins:
        return plugins[agent_name](contract, log_file)
    # Map agent_name to actual invocation
    if agent_name == "opencode":
        command = [
            "opencode",
            "run",
            "--agent",
            contract.get("agent", "build"),
            "--json",
            json.dumps(contract),
        ]
    elif agent_name == "copilot":
        command = ["copilot", "run", "--json", json.dumps(contract)]
    elif agent_name == "openai":
        command = ["openai", "run", "--json", json.dumps(contract)]
    elif agent_name == "gemini":
        command = ["gemini", "run", "--json", json.dumps(contract)]
    elif agent_name == "local":
        command = ["aider", "run", "--json", json.dumps(contract)]
    else:
        print(f"Unknown agent/model: {agent_name}", file=sys.stderr)
        return False
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        run_time = time.time() - start_time
        metrics["total_runs"] += 1
        metrics["successful_runs"] += 1
        metrics["agent_usage"][agent_name] = (
            metrics["agent_usage"].get(agent_name, 0) + 1
        )
        metrics["total_run_time"] += run_time
        map_agent_output_to_contract(result.stdout, contract)
        print(f"[{agent_name}] result:")
        print(result.stdout)
        if log_file:
            with open(log_file, "a") as log:
                log.write(f"[{agent_name}] result:\n{result.stdout}\n")
        return True
    except Exception as e:
        run_time = time.time() - start_time
        metrics["total_runs"] += 1
        metrics["failed_runs"] += 1
        metrics["agent_usage"][agent_name] = (
            metrics["agent_usage"].get(agent_name, 0) + 1
        )
        metrics["total_run_time"] += run_time
        print(f"[{agent_name}] Error: {e}", file=sys.stderr)
        if log_file:
            with open(log_file, "a") as log:
                log.write(f"[{agent_name}] Error: {e}\n")
        return False


def run_agent_chain(contract, agent_chain, log_file=None, notify_method="console"):
    contract_path = contract.get("contract_path")
    backup_path = contract_path + ".backup" if contract_path else None
    if backup_path:
        with open(backup_path, "w") as f:
            json.dump(contract, f)
        contract["backup_path"] = backup_path
    current_output = contract
    for i, agent_name in enumerate(agent_chain):
        if agent_available(agent_name):
            print(f"Chaining to agent/model: {agent_name}")
            # Modify contract with previous output if needed
            modified_contract = current_output.copy()
            modified_contract["previous_output"] = current_output.get("output", "")
            if run_agent(modified_contract, agent_name, log_file=log_file):
                # Assume agent sets "output" in contract
                current_output = modified_contract
                send_notification(
                    f"Agent chain step successful for {agent_name}", notify_method
                )
            else:
                send_notification(
                    f"Agent chain failed at {agent_name}, rolling back", notify_method
                )
                if backup_path:
                    rollback_agent_run(contract_path, backup_path)
                return False
        else:
            print(f"Agent {agent_name} not available, skipping in chain.")
    if backup_path:
        os.remove(backup_path)
    return True


def run_with_fallback(
    contract_path, dry_run=False, log_file=None, notify_method="console"
):
    start_time = time.time()
    with open(contract_path, "r") as f:
        contract = json.load(f)
    contract["contract_path"] = contract_path
    backup_path = contract_path + ".backup"
    with open(backup_path, "w") as f:
        json.dump(contract, f)
    contract["backup_path"] = backup_path
    try:
        contract = transform_contract_pre(contract)
        if not verify_contract_signature(contract):
            raise ValueError("Contract signature verification failed")
        validate_contract_multi_version(contract)
    except Exception as e:
        print(f"Contract validation failed: {e}", file=sys.stderr)
        send_notification(
            f"Contract validation failed for {contract_path}: {e}", notify_method
        )
        os.remove(backup_path)
        sys.exit(2)
    if dry_run:
        run_time = time.time() - start_time
        metrics["total_runs"] += 1
        metrics["successful_runs"] += 1  # Dry-run is considered successful validation
        metrics["total_run_time"] += run_time
        print("Dry-run: contract validated, no agent invoked.")
        send_notification(f"Dry-run successful for {contract_path}", notify_method)
        os.remove(backup_path)
        return
    # Try agents/models in priority order
    for agent_name in AGENT_PRIORITY:
        if agent_available(agent_name):
            print(f"Trying agent/model: {agent_name}")
            if run_agent(contract, agent_name, log_file=log_file):
                run_time = time.time() - start_time
                metrics["total_run_time"] += run_time
                contract = transform_contract_post(contract)
                send_notification(
                    f"Agent run successful for {contract_path} using {agent_name}",
                    notify_method,
                )
                os.remove(backup_path)
                return
    run_time = time.time() - start_time
    metrics["total_runs"] += 1
    metrics["failed_runs"] += 1
    metrics["total_run_time"] += run_time
    print("All agents/models failed or unavailable.", file=sys.stderr)
    send_notification(
        f"All agents failed for {contract_path}, rolling back", notify_method
    )
    rollback_agent_run(contract_path, backup_path)
    sys.exit(1)


def log_metrics(log_file=None):
    metrics_summary = f"\n--- Metrics Summary ---\nTotal Runs: {metrics['total_runs']}\nSuccessful Runs: {metrics['successful_runs']}\nFailed Runs: {metrics['failed_runs']}\nTotal Run Time: {metrics['total_run_time']:.2f}s\nAgent Usage: {json.dumps(metrics['agent_usage'], indent=2)}\n"
    print(metrics_summary)
    if log_file:
        with open(log_file, "a") as log:
            log.write(metrics_summary)


def send_notification(message, method="console"):
    if method == "console":
        print(f"[Notification] {message}")
    elif method == "email":
        smtp_server = os.getenv("AAS_SMTP_SERVER")
        smtp_port = int(os.getenv("AAS_SMTP_PORT", "587"))
        smtp_user = os.getenv("AAS_SMTP_USER")
        smtp_password = os.getenv("AAS_SMTP_PASSWORD")
        smtp_from = os.getenv("AAS_SMTP_FROM", smtp_user or "aas@localhost")
        smtp_to = os.getenv("AAS_SMTP_TO")
        if not smtp_server or not smtp_to:
            print(
                "[Notification] Email config missing; set AAS_SMTP_SERVER and AAS_SMTP_TO",
                file=sys.stderr,
            )
            return
        import smtplib
        from email.message import EmailMessage

        msg = EmailMessage()
        msg["Subject"] = "AAS Notification"
        msg["From"] = smtp_from
        msg["To"] = smtp_to
        msg.set_content(message)
        try:
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                if smtp_user and smtp_password:
                    server.login(smtp_user, smtp_password)
                server.send_message(msg)
            print(f"[Notification] Email sent to {smtp_to}")
        except Exception as exc:
            print(f"[Notification] Email failed: {exc}", file=sys.stderr)
    elif method == "discord":
        webhook_url = os.getenv("AAS_DISCORD_WEBHOOK")
        if not webhook_url:
            print(
                "[Notification] Discord webhook missing; set AAS_DISCORD_WEBHOOK",
                file=sys.stderr,
            )
            return
        try:
            import urllib.request

            payload = json.dumps({"content": message}).encode("utf-8")
            req = urllib.request.Request(
                webhook_url, data=payload, headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req)
            print("[Notification] Discord webhook sent")
        except Exception as exc:
            print(f"[Notification] Discord webhook failed: {exc}", file=sys.stderr)
    elif method == "slack":
        webhook_url = os.getenv("AAS_SLACK_WEBHOOK")
        if not webhook_url:
            print(
                "[Notification] Slack webhook missing; set AAS_SLACK_WEBHOOK",
                file=sys.stderr,
            )
            return
        try:
            import urllib.request

            payload = json.dumps({"text": message}).encode("utf-8")
            req = urllib.request.Request(
                webhook_url, data=payload, headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req)
            print("[Notification] Slack webhook sent")
        except Exception as exc:
            print(f"[Notification] Slack webhook failed: {exc}", file=sys.stderr)
    else:
        print(f"[Notification] Unknown method: {method}", file=sys.stderr)


def rollback_agent_run(contract_path, backup_path):
    # Simple rollback: restore original contract
    if os.path.exists(backup_path):
        os.rename(backup_path, contract_path)
        print(f"Rolled back contract to {backup_path}")
    else:
        print("No backup found for rollback", file=sys.stderr)


def generate_contract_template(schema_name, output_path):
    schema = load_schema(schema_name)
    template = {}
    for prop in schema.get("properties", {}):
        if prop == "schemaName":
            template[prop] = schema_name
        elif prop == "schemaVersion":
            template[prop] = "1.0.0"
        elif prop == "issuedUtc":
            template[prop] = "2026-01-13T00:00:00Z"
        elif prop == "commands":
            template[prop] = [{"type": "delay", "delayMs": 1000}]
        else:
            template[prop] = ""  # Placeholder
    with open(output_path, "w") as f:
        json.dump(template, f, indent=2)
    print(f"Contract template generated: {output_path}")


def status_endpoint(port=8080):
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class StatusHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/status":
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                status = {
                    "metrics": metrics,
                    "agent_priority": AGENT_PRIORITY,
                    "plugins": list(plugins.keys()),
                }
                self.wfile.write(json.dumps(status).encode())
            else:
                self.send_response(404)
                self.end_headers()

    server = HTTPServer(("localhost", port), StatusHandler)
    print(f"Status endpoint running on http://localhost:{port}/status")
    server.serve_forever()


def map_agent_output_to_contract(agent_output, contract):
    # Stub: Map agent output to contract response
    contract["response"] = agent_output
    return contract


def transform_contract_pre(contract):
    # Pre-processing hook
    return contract


def transform_contract_post(contract):
    # Post-processing hook
    return contract


def sign_contract(contract, key="dummy_key"):
    # Stub: Sign contract for security
    contract["signature"] = "signed_with_" + key
    return contract


def verify_contract_signature(contract):
    # Stub: Verify signature
    return True


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="OpenCode Adapter for AAS")
    parser.add_argument(
        "contract_json_paths", nargs="*", help="Path(s) to contract JSON file(s)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate contract only, do not invoke agent",
    )
    parser.add_argument("--log", help="Path to log file")
    parser.add_argument(
        "--notify",
        choices=["console", "email", "discord", "slack"],
        default="console",
        help="Notification method",
    )
    parser.add_argument(
        "--chain", nargs="+", help="Agent chain for sequential execution"
    )
    parser.add_argument(
        "--generate-template",
        nargs=2,
        metavar=("SCHEMA_NAME", "OUTPUT_PATH"),
        help="Generate contract template",
    )
    parser.add_argument(
        "--status", type=int, metavar="PORT", help="Start status endpoint on port"
    )
    args = parser.parse_args()
    if args.status:
        status_endpoint(args.status)
    elif args.generate_template:
        generate_contract_template(args.generate_template[0], args.generate_template[1])
    else:
        for contract_path in args.contract_json_paths:
            print(f"\nProcessing contract: {contract_path}")
            if args.chain:
                with open(contract_path, "r") as f:
                    contract = json.load(f)
                try:
                    validate_contract_multi_version(contract)
                except Exception as e:
                    print(f"Contract validation failed: {e}", file=sys.stderr)
                    sys.exit(2)
                if args.dry_run:
                    print("Dry-run: contract validated, no agent invoked.")
                    continue  # Use continue instead of return to process next contract
                run_agent_chain(
                    contract, args.chain, log_file=args.log, notify_method=args.notify
                )
            else:
                run_with_fallback(
                    contract_path,
                    dry_run=args.dry_run,
                    log_file=args.log,
                    notify_method=args.notify,
                )
        log_metrics(log_file=args.log)
