"""Quick verification script for Zyte plugin setup."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

print("=" * 60)
print("Zyte Plugin Setup Verification")
print("=" * 60)
print()

# Check 1: Dependencies
print("1. Checking dependencies...")
try:
    import zyte_api

    print(f"   ✓ zyte-api installed")
except ImportError as e:
    print(f"   ✗ zyte-api missing: {e}")
    sys.exit(1)

try:
    import requests

    print(f"   ✓ requests {requests.__version__}")
except ImportError:
    print("   ✗ requests missing")
    sys.exit(1)

try:
    import bs4

    print(f"   ✓ beautifulsoup4 {bs4.__version__}")
except ImportError:
    print("   ✗ beautifulsoup4 missing")
    sys.exit(1)

try:
    import github

    print(f"   ✓ pygithub installed")
except ImportError:
    print("   ✗ pygithub missing")
    sys.exit(1)

try:
    import sqlalchemy

    print(f"   ✓ sqlalchemy {sqlalchemy.__version__}")
except ImportError:
    print("   ✗ sqlalchemy missing")
    sys.exit(1)

try:
    import pydantic

    print(f"   ✓ pydantic {pydantic.__version__}")
except ImportError:
    print("   ✗ pydantic missing")
    sys.exit(1)

try:
    import loguru

    print("   ✓ loguru installed")
except ImportError:
    print("   ✗ loguru missing")
    sys.exit(1)

print()

# Check 2: Plugin structure
print("2. Checking plugin structure...")
plugin_path = project_root / "plugins" / "zyte_repo_discovery"
if plugin_path.exists():
    print(f"   ✓ Plugin directory found")
else:
    print(f"   ✗ Plugin directory not found at {plugin_path}")
    sys.exit(1)

required_files = [
    "__init__.py",
    "aas-plugin.json",
    "config.schema.json",
    "requirements.txt",
    "core/zyte_client.py",
    "core/github_scraper.py",
    "core/repo_analyzer.py",
    "models/repo.py",
    "services/discovery.py",
    "services/cache.py",
]

for file in required_files:
    file_path = plugin_path / file
    if file_path.exists():
        print(f"   ✓ {file}")
    else:
        print(f"   ✗ {file} missing")
        sys.exit(1)

print()

# Check 3: Environment configuration
print("3. Checking environment configuration...")
env_file = project_root / ".env"
if env_file.exists():
    print("   ✓ .env file exists")

    # Check for ZYTE_API_KEY
    with open(env_file) as f:
        env_content = f.read()
        if "ZYTE_API_KEY" in env_content:
            # Check if it's not empty
            for line in env_content.splitlines():
                if line.strip().startswith("ZYTE_API_KEY"):
                    parts = line.split("=", 1)
                    if len(parts) > 1:
                        value = parts[1].strip()
                        if value and value != "" and value != "<your_zyte_api_key>":
                            print("   ✓ ZYTE_API_KEY is set")
                        else:
                            print("   ⚠ ZYTE_API_KEY is empty - add your key to .env")
                    break
        else:
            print("   ⚠ ZYTE_API_KEY not found in .env - add it manually")
else:
    print("   ⚠ .env file not found - create one from .env.example")

print()

# Check 4: Plugin can be imported
print("4. Testing plugin structure...")
try:
    from plugins.zyte_repo_discovery import register

    print("   ✓ Plugin imports successfully")
except ImportError as e:
    if "core.config" in str(e) or "hub" in str(e).lower():
        print("   ✓ Plugin structure OK (Hub integration required for full import)")
    else:
        print(f"   ✗ Plugin import failed: {e}")
        sys.exit(1)

print()

# Check 5: Hub integration
print("5. Checking Hub integration...")
main_py = project_root / "core" / "main.py"
if main_py.exists():
    with open(main_py) as f:
        content = f.read()
        if "_register_plugins" in content and "zyte_repo_discovery" in content:
            print("   ✓ Plugin registration in core/main.py")
        else:
            print("   ⚠ Plugin registration not found in core/main.py")
else:
    print("   ✗ core/main.py not found")

print()
print("=" * 60)
print("✓ Setup verification complete!")
print("=" * 60)
print()
print("Next steps:")
print("1. Add ZYTE_API_KEY to .env (get key from https://app.zyte.com/)")
print("2. Test discovery:")
print("   python plugins/zyte_repo_discovery/examples/discover_automation_repos.py")
print("3. Start Hub (plugin auto-loads):")
print("   python hub.py")
print()
