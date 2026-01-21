#!/bin/bash

# Zyte Repository Discovery Plugin - Setup Script
# Usage: bash plugins/zyte_repo_discovery/SETUP.sh

set -e

echo "================================================"
echo "Zyte Repository Discovery Plugin - Setup"
echo "================================================"
echo ""

# Step 1: Check Python version
echo "Step 1: Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "✓ Python $python_version detected"
echo ""

# Step 2: Install dependencies
echo "Step 2: Installing plugin dependencies..."
if pip install -q -r plugins/zyte_repo_discovery/requirements.txt; then
    echo "✓ Dependencies installed successfully"
else
    echo "✗ Failed to install dependencies"
    exit 1
fi
echo ""

# Step 3: Verify .env configuration
echo "Step 3: Checking .env configuration..."
if [ -f .env ]; then
    if grep -q "ZYTE_API_KEY" .env; then
        echo "✓ ZYTE_API_KEY found in .env"
    else
        echo "⚠ ZYTE_API_KEY not found in .env"
        echo "  Add the following to .env:"
        echo "  ZYTE_API_KEY=<your_zyte_api_key>"
    fi
else
    echo "⚠ .env file not found"
    echo "  Create .env with:"
    echo "  ZYTE_API_KEY=<your_zyte_api_key>"
fi
echo ""

# Step 4: Test Zyte connectivity (optional)
echo "Step 4: Testing Zyte API connectivity..."
python3 << 'EOF'
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("ZYTE_API_KEY")
if not api_key:
    print("⚠ ZYTE_API_KEY not set; skipping connectivity test")
else:
    try:
        from plugins.zyte_repo_discovery.core.zyte_client import ZyteClient
        
        async def test_connection():
            client = ZyteClient(api_key=api_key, timeout=10)
            result = await client.health_check()
            return result
        
        result = asyncio.run(test_connection())
        if result:
            print("✓ Zyte API connection successful")
        else:
            print("✗ Zyte API connection failed")
            print("  Check your API key in .env")
    except Exception as e:
        print(f"⚠ Could not verify Zyte connection: {e}")
EOF
echo ""

# Step 5: Create cache directory
echo "Step 5: Preparing cache directory..."
mkdir -p artifacts
echo "✓ Cache directory ready at artifacts/zyte_discovery.db"
echo ""

echo "================================================"
echo "Setup Complete!"
echo "================================================"
echo ""
echo "Next steps:"
echo "1. Verify ZYTE_API_KEY in .env"
echo "2. Run example: python plugins/zyte_repo_discovery/examples/discover_automation_repos.py"
echo "3. Or start Hub: python hub.py (plugin auto-loads)"
echo ""
