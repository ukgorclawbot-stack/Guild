@echo off
setlocal
rem Tray launcher for WSL-managed hub (starts systemd service + tray UI).
cd /d "%~dp0\.."

set "AAS_HUB_WSL=1"
set "AAS_HEALTH_URL=https://hub.aaroneous.me/status"

set "PYTHON_SYS="
for %%P in ("%LocalAppData%\Programs\Python\Python312\python.exe" "%LocalAppData%\Programs\Python\Python311\python.exe" "%LocalAppData%\Programs\Python\Python310\python.exe") do (
  if not defined PYTHON_SYS if exist "%%~fP" set "PYTHON_SYS=%%~fP"
)
if not defined PYTHON_SYS (
  for /f "delims=" %%P in ('where python 2^>nul') do if not defined PYTHON_SYS set "PYTHON_SYS=%%P"
)
if not defined PYTHON_SYS (
  echo [!] No system Python found in PATH or LocalAppData.
  echo     Install Python 3.12 (recommended) and rerun.
  exit /b 1
)

set "PYTHONW=%cd%\.venv\Scripts\pythonw.exe"
set "PYTHONX=%cd%\.venv\Scripts\python.exe"

if not exist "%PYTHONX%" (
  echo [*] Creating venv at .venv ...
  "%PYTHON_SYS%" -m venv .venv
)

if not exist "%PYTHONX%" (
  echo [!] Could not find python in .venv\Scripts after creation attempt.
  echo     Install Python 3.12 and rerun.
  exit /b 1
)

if not exist "%PYTHONW%" (
  set "PYTHONW=%PYTHONX%"
)

if not exist "%cd%\.venv\Lib\site-packages\loguru" (
  echo [*] Installing dependencies (logged to artifacts\setup.log)...
  "%cd%\.venv\Scripts\pip.exe" install -r "%cd%\requirements.txt" > "%cd%\artifacts\setup.log" 2>&1
)

rem Ensure WSL hub service is up.
wsl.exe -e bash -lc "systemctl --user start aas-hub" >nul 2>&1

start "" /min "%PYTHONW%" "%cd%\scripts\aas_tray.py"
endlocal
exit /b 0
