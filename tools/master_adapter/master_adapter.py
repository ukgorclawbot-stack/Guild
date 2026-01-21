import json
import sys
import os
import importlib.util

try:
    import jsonschema
except ImportError:
    print("Please install jsonschema: pip install jsonschema", file=sys.stderr)
    sys.exit(1)

REGISTRY_PATH = os.path.join(os.path.dirname(__file__), "adapter_registry.json")
SCHEMA_DIR = os.path.join(os.path.dirname(__file__), "../../contracts/schema")


def load_registry():
    with open(REGISTRY_PATH, "r") as f:
        return json.load(f)


def load_schema(schema_name):
    schema_file = {
        "CommandBatch": "command-batch.v1.schema.json",
        "GameStateSnapshot": "snapshot.v1.schema.json",
        "HandoffEnvelope": "handoff-envelope.v1.schema.json",
        "HomeDeviceControl": "home-device-control.v1.schema.json",
    }.get(schema_name)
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


def convert_plugin(plugin_name, plugin_config):
    # Stub: Convert external tool to local plugin
    converted_path = os.path.join(
        os.path.dirname(__file__), "plugins", f"{plugin_name}_converted.py"
    )
    with open(converted_path, "w") as f:
        f.write(
            f"""
def {plugin_name}_run(contract, log_file=None):
    # Converted logic for {plugin_name}
    return True

def register_plugin():
    return "{plugin_name}", {plugin_name}_run
"""
        )
    plugin_config["converted"] = True
    return converted_path


def load_plugins():
    registry = load_registry()
    plugins = {}
    for name, config in registry["plugins"].items():
        if not config.get("converted", False):
            convert_plugin(name, config)

        # Support both standard and mimic-prefixed plugins
        plugin_filename = f"{name}_converted.py"
        plugin_path = os.path.join(
            os.path.dirname(__file__), "plugins", plugin_filename
        )

        if os.path.exists(plugin_path):
            try:
                spec = importlib.util.spec_from_file_location(name, plugin_path)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    if hasattr(module, "register_plugin"):
                        p_name, p_func = module.register_plugin()
                        plugins[p_name] = p_func
            except Exception as e:
                print(f"Error loading plugin {name}: {e}", file=sys.stderr)
    return plugins


def run_plugins(plugins, contract, log_file=None):
    results = {}
    # Initialize shared state for the execution session
    if "shared_state" not in contract:
        contract["shared_state"] = {}

    for name, func in plugins.items():
        try:
            # Pass the contract which now may contain shared_state and mimic_context
            result = func(contract, log_file=log_file)
            results[name] = {"success": result, "error": None}
        except Exception as e:
            results[name] = {"success": False, "error": str(e)}
            if log_file:
                with open(log_file, "a") as log:
                    log.write(f"Plugin {name} error: {e}\n")
    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Master Adapter for AAS")
    parser.add_argument("contract_json_path", help="Path to contract JSON file")
    parser.add_argument("--plugins", nargs="+", help="Plugins to run")
    parser.add_argument("--log", help="Path to log file")
    args = parser.parse_args()

    with open(args.contract_json_path, "r") as f:
        contract = json.load(f)
    validate_contract(contract)

    registry = load_registry()
    selected_plugins = args.plugins or registry["default_plugins"]
    plugins = load_plugins()
    filtered_plugins = {k: v for k, v in plugins.items() if k in selected_plugins}

    results = run_plugins(filtered_plugins, contract, log_file=args.log)
    print("Plugin Results:", json.dumps(results, indent=2))
