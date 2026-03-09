#!/usr/bin/env python3
"""
Generates a .env file from an environment contract.

Usage:
    python scripts/generate_env_from_contract.py --contract config/env-contract.json --output .env
    python scripts/generate_env_from_contract.py --contract config/env-contract.json --output .env --interactive
    python scripts/generate_env_from_contract.py --contract config/env-contract.json --from-example .env.example --output .env

Description:
    Reads an env-contract.json and generates a .env file with:
    - All required keys with safe defaults or user-provided values
    - Optional keys (if --include-optional flag is set)
    - Properly formatted comments from contract descriptions
    - Value validation against contract patterns

Modes:
    1. Default: Generate .env with contract defaults
    2. Interactive: Prompt user for each value
    3. From-example: Use .env.example values where available, prompt for missing required fields
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


class Colors:
    """ANSI color codes for terminal output."""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def load_contract(contract_path: Path) -> Dict[str, Any]:
    """Load and validate environment contract JSON."""
    try:
        with open(contract_path, 'r', encoding='utf-8') as f:
            contract = json.load(f)
    except FileNotFoundError:
        print(f"{Colors.FAIL}❌ Contract file not found: {contract_path}{Colors.ENDC}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"{Colors.FAIL}❌ Invalid JSON in contract file: {e}{Colors.ENDC}")
        sys.exit(1)

    # Normalize contract format
    # Support two formats:
    # 1. {"required": [...], "optional": [...]} - current AAS format
    # 2. {"environment_variables": {...}} - alternative format
    
    if 'required' in contract or 'optional' in contract:
        # Convert to normalized format
        env_vars = {}
        
        for var in contract.get('required', []):
            key = var['key']
            env_vars[key] = {
                'required': True,
                'pattern': var.get('pattern', ''),
                'description': var.get('description', f'Required variable: {key}'),
                'default': var.get('default', '')
            }
        
        for var in contract.get('optional', []):
            key = var['key']
            env_vars[key] = {
                'required': False,
                'pattern': var.get('pattern', ''),
                'description': var.get('description', f'Optional variable: {key}'),
                'default': var.get('default', '')
            }
        
        return {'environment_variables': env_vars}
    
    elif 'environment_variables' in contract:
        return contract
    
    else:
        print(f"{Colors.FAIL}❌ Contract must have 'required'/'optional' keys or 'environment_variables' key{Colors.ENDC}")
        sys.exit(1)


def load_example_env(example_path: Path) -> Dict[str, str]:
    """Load existing .env.example file and parse key-value pairs."""
    env_values = {}
    
    if not example_path.exists():
        return env_values

    with open(example_path, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue
            
            # Parse KEY=VALUE
            if '=' in line:
                key, value = line.split('=', 1)
                env_values[key.strip()] = value.strip()
    
    return env_values


def validate_value(value: str, pattern: Optional[str]) -> bool:
    """Validate value against regex pattern."""
    if not pattern:
        return True
    
    try:
        return bool(re.fullmatch(pattern, value))
    except re.error:
        return False


def get_default_value(var_name: str, var_config: Dict[str, Any]) -> str:
    """Get safe default value for a variable."""
    # If contract specifies a default, use it
    if 'default' in var_config:
        return str(var_config['default'])
    
    # Generate safe placeholder based on pattern
    pattern = var_config.get('pattern', '')
    
    # Common patterns
    if 'localhost' in pattern.lower() or '127\\.0\\.0\\.1' in pattern:
        return 'localhost'
    elif 'http' in pattern.lower():
        return 'http://localhost:3000'
    elif 'true|false' in pattern.lower():
        return 'false'
    elif r'\d+' in pattern or 'integer' in var_config.get('type', '').lower():
        return '0'
    elif 'path' in var_name.lower() or 'dir' in var_name.lower():
        return '/path/to/resource'
    elif 'port' in var_name.lower():
        return '8080'
    elif 'key' in var_name.lower() or 'secret' in var_name.lower() or 'token' in var_name.lower():
        return 'your-secret-here'
    else:
        return 'CHANGE_ME'


def prompt_for_value(var_name: str, var_config: Dict[str, Any], default_value: str) -> str:
    """Interactively prompt user for variable value."""
    description = var_config.get('description', 'No description provided')
    pattern = var_config.get('pattern', '')
    required = var_config.get('required', False)
    
    print(f"\n{Colors.OKCYAN}📝 {var_name}{Colors.ENDC}")
    print(f"   Description: {description}")
    if pattern:
        print(f"   Pattern: {pattern}")
    print(f"   Default: {default_value}")
    print(f"   Required: {'Yes' if required else 'No'}")
    
    while True:
        value = input(f"   {Colors.BOLD}Enter value (or press Enter for default): {Colors.ENDC}").strip()
        
        # Use default if empty
        if not value:
            value = default_value
        
        # Validate against pattern
        if pattern and not validate_value(value, pattern):
            print(f"   {Colors.WARNING}⚠️  Value doesn't match pattern: {pattern}{Colors.ENDC}")
            retry = input(f"   Try again? (y/n): ").strip().lower()
            if retry != 'y':
                value = default_value
                break
        else:
            break
    
    return value


def generate_env_file(
    contract: Dict[str, Any],
    output_path: Path,
    interactive: bool = False,
    example_values: Optional[Dict[str, str]] = None,
    include_optional: bool = False
) -> None:
    """Generate .env file from contract."""
    
    env_vars = contract['environment_variables']
    lines = []
    
    # Header comment
    lines.append("# Generated .env file from contract")
    lines.append("# Do not commit this file to version control")
    lines.append("# Copy from .env.example and customize for your environment")
    lines.append("")
    
    # Process each variable
    for var_name, var_config in env_vars.items():
        required = var_config.get('required', False)
        
        # Skip optional variables unless requested
        if not required and not include_optional:
            continue
        
        # Add description as comment
        description = var_config.get('description', '')
        if description:
            lines.append(f"# {description}")
        
        # Add pattern hint if available
        pattern = var_config.get('pattern', '')
        if pattern:
            lines.append(f"# Pattern: {pattern}")
        
        # Determine value
        if example_values and var_name in example_values:
            # Use value from .env.example
            value = example_values[var_name]
        else:
            # Get default value
            default_value = get_default_value(var_name, var_config)
            
            if interactive:
                value = prompt_for_value(var_name, var_config, default_value)
            else:
                value = default_value
        
        # Write key-value pair
        lines.append(f"{var_name}={value}")
        lines.append("")  # Blank line between entries
    
    # Write to file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    print(f"\n{Colors.OKGREEN}✅ Generated .env file: {output_path}{Colors.ENDC}")
    
    # Count variables
    required_count = sum(1 for v in env_vars.values() if v.get('required', False))
    optional_count = len(env_vars) - required_count
    print(f"   - {required_count} required variable(s)")
    if include_optional:
        print(f"   - {optional_count} optional variable(s)")
    
    print(f"\n{Colors.WARNING}⚠️  Remember to:{Colors.ENDC}")
    print("   1. Review and update generated values")
    print("   2. Never commit .env to version control")
    print("   3. Run validation: python scripts/validate_env_contract.py")


def main():
    parser = argparse.ArgumentParser(
        description='Generate .env file from environment contract',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Generate .env with defaults
    python scripts/generate_env_from_contract.py --contract config/env-contract.json --output .env

    # Interactive mode (prompt for each value)
    python scripts/generate_env_from_contract.py --contract config/env-contract.json --output .env --interactive

    # Use .env.example values where available
    python scripts/generate_env_from_contract.py --contract config/env-contract.json --from-example .env.example --output .env

    # Include optional variables
    python scripts/generate_env_from_contract.py --contract config/env-contract.json --output .env --include-optional
        """
    )
    
    parser.add_argument(
        '--contract',
        type=Path,
        required=True,
        help='Path to environment contract JSON file'
    )
    
    parser.add_argument(
        '--output',
        type=Path,
        default=Path('.env'),
        help='Output path for generated .env file (default: .env)'
    )
    
    parser.add_argument(
        '--interactive',
        action='store_true',
        help='Interactively prompt for each value'
    )
    
    parser.add_argument(
        '--from-example',
        type=Path,
        help='Use values from existing .env.example file where available'
    )
    
    parser.add_argument(
        '--include-optional',
        action='store_true',
        help='Include optional variables in generated file'
    )
    
    parser.add_argument(
        '--force',
        action='store_true',
        help='Overwrite existing .env file without prompting'
    )
    
    args = parser.parse_args()
    
    # Check if output file exists
    if args.output.exists() and not args.force:
        print(f"{Colors.WARNING}⚠️  Output file already exists: {args.output}{Colors.ENDC}")
        overwrite = input("Overwrite? (y/n): ").strip().lower()
        if overwrite != 'y':
            print("Aborted.")
            sys.exit(0)
    
    # Load contract
    print(f"{Colors.HEADER}🔧 Loading environment contract...{Colors.ENDC}")
    contract = load_contract(args.contract)
    print(f"   Found {len(contract['environment_variables'])} variable(s)")
    
    # Load example values if provided
    example_values = None
    if args.from_example:
        print(f"{Colors.HEADER}📋 Loading values from {args.from_example}...{Colors.ENDC}")
        example_values = load_example_env(args.from_example)
        print(f"   Found {len(example_values)} existing value(s)")
    
    # Generate .env file
    print(f"{Colors.HEADER}🚀 Generating .env file...{Colors.ENDC}")
    generate_env_file(
        contract=contract,
        output_path=args.output,
        interactive=args.interactive,
        example_values=example_values,
        include_optional=args.include_optional
    )


if __name__ == '__main__':
    main()
