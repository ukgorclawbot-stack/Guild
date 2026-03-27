import json
import argparse
import sys
from pathlib import Path
from datetime import datetime
import jsonschema
from typing import Dict, Any

REPO_ROOT = Path(__file__).parent.parent.parent
SCHEMA_PATH = REPO_ROOT / "docs/planning/prompting/PROMPT_PACKET_SCHEMA_V1.json"
PACKS_ROOT = REPO_ROOT / "docs/planning/prompting/packs"


def load_schema() -> Dict[str, Any]:
    if not SCHEMA_PATH.exists():
        print(f"Error: Schema not found at {SCHEMA_PATH}")
        sys.exit(1)
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_packet(packet: Dict[str, Any], schema: Dict[str, Any]):
    try:
        jsonschema.validate(instance=packet, schema=schema)
    except jsonschema.ValidationError as e:
        print(f"Error: Packet validation failed: {e.message}")
        sys.exit(1)


def generate_context_pack(packet: Dict[str, Any]) -> str:
    # In a real scenario, this might pull actual file contents
    # For now, it's a summary of the packet
    return json.dumps(packet, indent=2)


def generate_gemini_prompt(packet: Dict[str, Any]) -> str:
    authorities = "\n".join([f"- {a}" for a in packet["authorities"]])
    file_scope = "\n".join([f"- {f}" for f in packet["file_scope"]])
    constraints = "\n".join([f"- {c}" for c in packet["constraints"]])
    validation = "\n".join([f"- `{v}`" for v in packet["validation_commands"]])
    output_contract = "\n".join([f"- {o}" for o in packet["output_contract"]])

    delta_section = ""
    if "delta_summary" in packet:
        delta_section = f"## Delta Summary (Continuation from {packet.get('continuation_from_packet_id', 'unknown')})\n\n{packet['delta_summary']}\n\n"

    prompt = f"""# Gemini Implementation Prompt: {packet["packet_id"]}

Objective: {packet["objective"]}
Lane: {packet["lane"]}
Token Budget: {packet["token_budget"]}

{delta_section}## Authority Order

{authorities}

## File Scope

{file_scope}

## Constraints

{constraints}

## Execution Loop (Mandatory)

1. Plan (small batch)
2. Pre-mortem
3. Implement
4. Verify gates
5. Self-critique
6. Independent audit
7. Continue or `safety_stop`

## Validation Commands

{validation}

## Output Contract

{output_contract}

Start now.
"""
    return prompt


def generate_operator_card(packet: Dict[str, Any]) -> str:
    card = f"""# Operator Card: {packet["packet_id"]}

- **Objective**: {packet["objective"]}
- **Lane**: {packet["lane"]}
- **Packet ID**: `{packet["packet_id"]}`
- **Date**: {datetime.now().strftime("%Y-%m-%d")}

## Execution Command

```powershell
Get-Content ".\\docs\\planning\\prompting\\packs\\{datetime.now().strftime("%Y-%m-%d")}\\{packet["packet_id"]}\\gemini_prompt.md" -Raw | gemini
```

## Verification Checklist

- [ ] Files changed are within scope
- [ ] Validation commands pass
- [ ] No secrets leaked
"""
    return card


def generate_verification_report() -> str:
    return f"""# Verification Report

Status: PENDING
Date: {datetime.now().strftime("%Y-%m-%d")}

## Gates

1. Scope gate: [ ]
2. Contract gate: [ ]
3. Quality gate: [ ]
4. Drift gate: [ ]
5. Token gate: [ ]

## Decision
- decision: PENDING
- root_cause: N/A
- minimal_fix_plan: N/A
"""


def main():
    parser = argparse.ArgumentParser(description="Build a Gemini Prompt Packet.")
    parser.add_argument("input_json", type=str, help="Path to the input JSON file for the packet.")
    parser.add_argument("--output-dir", type=str, help="Optional output directory (overrides default).")
    args = parser.parse_args()

    input_path = Path(args.input_json)
    if not input_path.exists():
        print(f"Error: Input file {input_path} not found.")
        sys.exit(1)

    with open(input_path, "r", encoding="utf-8") as f:
        packet_data = json.load(f)

    schema = load_schema()
    validate_packet(packet_data, schema)

    packet_id = packet_data["packet_id"]
    date_str = datetime.now().strftime("%Y-%m-%d")

    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = PACKS_ROOT / date_str / packet_id

    output_dir.mkdir(parents=True, exist_ok=True)


    # Generate files
    with open(output_dir / "context_pack.json", "w", encoding="utf-8") as f:
        f.write(generate_context_pack(packet_data))

    with open(output_dir / "gemini_prompt.md", "w", encoding="utf-8") as f:
        f.write(generate_gemini_prompt(packet_data))

    with open(output_dir / "operator_card.md", "w", encoding="utf-8") as f:
        f.write(generate_operator_card(packet_data))

    with open(output_dir / "verification_report.md", "w", encoding="utf-8") as f:
        f.write(generate_verification_report())

    print(f"Successfully generated prompt packet: {packet_id}")
    print(f"Location: {output_dir}")


if __name__ == "__main__":
    main()
