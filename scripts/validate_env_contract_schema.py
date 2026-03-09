#!/usr/bin/env python3
"""Validate env-contract.json against env-contract.schema.json."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate env contract schema")
    parser.add_argument("--contract", default="config/env-contract.json")
    parser.add_argument("--schema", default="config/env-contract.schema.json")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    contract_path = Path(args.contract)
    schema_path = Path(args.schema)

    try:
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"env contract schema validation failed\n - unable to read contract: {exc}")
        return 1
    except json.JSONDecodeError as exc:
        print(f"env contract schema validation failed\n - contract is not valid JSON: {exc}")
        return 1

    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"env contract schema validation failed\n - unable to read schema: {exc}")
        return 1
    except json.JSONDecodeError as exc:
        print(f"env contract schema validation failed\n - schema is not valid JSON: {exc}")
        return 1

    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(contract), key=lambda error: list(error.path))
    if errors:
        print("env contract schema validation failed")
        for error in errors:
            location = ".".join(str(x) for x in error.path) or "<root>"
            print(f" - {location}: {error.message}")
        return 1

    print("env contract schema validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
