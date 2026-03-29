param (
    [switch]$Full = $false
)

$ErrorActionPreference = "Stop"

Write-Host "Setting up AaroneousAutomationSuite Windows Environment..." -ForegroundColor Cyan

# 1. Check Python Version
$pythonPath = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonPath) {
    Write-Host "Python not found. Please install Python 3.11+ from https://www.python.org/downloads/windows/" -ForegroundColor Red
    exit 1
}

$pythonVersionRaw = & python --version
if ($pythonVersionRaw -match "Python (\d+)\.(\d+)") {
    $major = [int]$matches[1]
    $minor = [int]$matches[2]
    if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 11)) {
        Write-Host "Python 3.11+ is required. Found $pythonVersionRaw. Please upgrade." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Could not determine Python version. Proceeding anyway..." -ForegroundColor Yellow
}

# 2. Create Virtual Environment
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment in .venv..."
    & python -m venv .venv
}

# 3. Activate venv
$venvActivate = ".\.venv\Scripts\Activate.ps1"
if (Test-Path $venvActivate) {
    . $venvActivate
} else {
    Write-Host "Failed to find virtual environment activation script." -ForegroundColor Red
    exit 1
}

# Upgrade pip
Write-Host "Upgrading pip..."
& python -m pip install --upgrade pip

# Install requirements
Write-Host "Installing core requirements..."
& pip install -r requirements-core.txt

if ($Full) {
    Write-Host "Installing full requirements (UI, ML, Automation)..."
    & pip install -r requirements-ui.txt
    & pip install -r requirements-ml.txt
    & pip install -r requirements-automation.txt
} else {
    Write-Host "Installing UI requirements..."
    & pip install -r requirements-ui.txt
}

# 4. .env Bootstrapping
if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Write-Host "Copying .env.example to .env..."
        Copy-Item ".env.example" ".env"
        Write-Host "Please edit .env to set your configuration (e.g., OPENAI_API_KEY)" -ForegroundColor Yellow
    }
}

# 5. Create Directories
$dirs = @("artifacts", "logs")
foreach ($dir in $dirs) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
}

Write-Host "Setup complete!" -ForegroundColor Green
Write-Host "To start the hub, run:" -ForegroundColor Cyan
Write-Host "  .\.venv\Scripts\Activate.ps1"
Write-Host "  python hub.py"
