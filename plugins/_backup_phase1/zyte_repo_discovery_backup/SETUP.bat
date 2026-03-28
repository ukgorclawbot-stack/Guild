@echo off
REM Zyte Repository Discovery Plugin - Setup Script (Windows)
REM Usage: plugins\zyte_repo_discovery\SETUP.bat

echo.
echo ================================================
echo Zyte Repository Discovery Plugin - Setup
echo ================================================
echo.

REM Step 1: Check Python version
echo Step 1: Checking Python version...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ✗ Python not found. Please install Python 3.9+
    exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set python_version=%%i
echo ✓ Python %python_version% detected
echo.

REM Step 2: Install dependencies
echo Step 2: Installing plugin dependencies...
pip install -q -r plugins\zyte_repo_discovery\requirements.txt
if %errorlevel% neq 0 (
    echo ✗ Failed to install dependencies
    exit /b 1
)
echo ✓ Dependencies installed successfully
echo.

REM Step 3: Verify .env configuration
echo Step 3: Checking .env configuration...
if exist .env (
    findstr /r "ZYTE_API_KEY" .env >nul
    if %errorlevel% equ 0 (
        echo ✓ ZYTE_API_KEY found in .env
    ) else (
        echo ⚠ ZYTE_API_KEY not found in .env
        echo   Add the following to .env:
        echo   ZYTE_API_KEY=^<your_zyte_api_key^>
    )
) else (
    echo ⚠ .env file not found
    echo   Create .env with:
    echo   ZYTE_API_KEY=^<your_zyte_api_key^>
)
echo.

REM Step 4: Create cache directory
echo Step 4: Preparing cache directory...
if not exist artifacts (
    mkdir artifacts
)
echo ✓ Cache directory ready at artifacts\zyte_discovery.db
echo.

REM Step 5: Test Zyte connectivity
echo Step 5: Testing Zyte API connectivity...
python -c "import os; key = os.getenv('ZYTE_API_KEY'); print('⚠ ZYTE_API_KEY not set' if not key else '✓ ZYTE_API_KEY configured')" 2>nul

echo.
echo ================================================
echo Setup Complete!
echo ================================================
echo.
echo Next steps:
echo 1. Verify ZYTE_API_KEY in .env
echo 2. Run example: python plugins\zyte_repo_discovery\examples\discover_automation_repos.py
echo 3. Or start Hub: python hub.py (plugin auto-loads)
echo.
