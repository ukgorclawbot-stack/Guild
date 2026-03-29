#!/usr/bin/env bash

set -e

FULL_INSTALL=false

for arg in "$@"; do
    case $arg in
        --full|-f)
        FULL_INSTALL=true
        shift
        ;;
    esac
done

echo -e "\033[1;36mSetting up AaroneousAutomationSuite Linux Environment...\033[0m"

# 1. Check Python Version
if ! command -v python3 &> /dev/null; then
    echo -e "\033[1;31mPython 3 not found. Please install Python 3.11+.\033[0m"
    exit 1
fi

PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
if [[ $(echo -e "3.11\n$PYTHON_VERSION" | sort -V | head -n1) != "3.11" ]]; then
    echo -e "\033[1;31mPython 3.11+ is required. Found $PYTHON_VERSION. Please upgrade.\033[0m"
    exit 1
fi

# 2. Create Virtual Environment
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment in .venv..."
    python3 -m venv .venv
fi

# 3. Activate venv
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
else
    echo -e "\033[1;31mFailed to find virtual environment activation script.\033[0m"
    exit 1
fi

# Upgrade pip
echo "Upgrading pip..."
python -m pip install --upgrade pip

# Install requirements
echo "Installing core requirements..."
pip install -r requirements-core.txt

if [ "$FULL_INSTALL" = true ]; then
    echo "Installing full requirements (UI, ML, Automation)..."
    pip install -r requirements-ui.txt
    pip install -r requirements-ml.txt
    pip install -r requirements-automation.txt
else
    echo "Installing UI requirements..."
    pip install -r requirements-ui.txt
fi

# 4. .env Bootstrapping
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo "Copying .env.example to .env..."
        cp .env.example .env
        echo -e "\033[1;33mPlease edit .env to set your configuration (e.g., OPENAI_API_KEY)\033[0m"
    fi
fi

# 5. Create Directories
mkdir -p artifacts logs

echo -e "\033[1;32mSetup complete!\033[0m"
echo -e "\033[1;36mTo start the hub, run:\033[0m"
echo "  source .venv/bin/activate"
echo "  python hub.py"
