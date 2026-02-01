@echo off
setlocal EnableExtensions

set "ROOT=%~dp0.."
pushd "%ROOT%" >nul

set "PYTHON_EXE=%~1"
if "%PYTHON_EXE%"=="" (
  set "PYTHON_EXE=python"
) else (
  if /I "%PYTHON_EXE:~0,2%"=="--" (
    set "PYTHON_EXE=python"
  ) else (
    shift /1
  )
)

:parse_args
if "%~1"=="" goto after_args
if /I "%~1"=="--provider" (
  set "AAS_LOCAL_AGENT_TUNNEL_PROVIDER=%~2"
  shift /1
  shift /1
  goto parse_args
)
if /I "%~1"=="--tailscale-funnel" (
  set "AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL=true"
  shift /1
  goto parse_args
)
if /I "%~1"=="--no-tailscale-funnel" (
  set "AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL=false"
  shift /1
  goto parse_args
)
if /I "%~1"=="--tailscale-hostname" (
  set "AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_HOSTNAME=%~2"
  shift /1
  shift /1
  goto parse_args
)
if /I "%~1"=="--tailscale-url" (
  set "AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_URL=%~2"
  shift /1
  shift /1
  goto parse_args
)
if /I "%~1"=="--tailscale-bin" (
  set "AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_BIN=%~2"
  shift /1
  shift /1
  goto parse_args
)
shift /1
goto parse_args
:after_args

where "%PYTHON_EXE%" >nul 2>nul
if errorlevel 1 (
  if not exist "%PYTHON_EXE%" (
    echo Python not found: %PYTHON_EXE%
    popd
    exit /b 1
  )
)

set "VENV_DIR=%ROOT%\.venv"
if exist "%VENV_DIR%" (
  if not exist "%VENV_DIR%\Scripts\python.exe" (
    rmdir /s /q "%VENV_DIR%"
  ) else if not exist "%VENV_DIR%\pyvenv.cfg" (
    rmdir /s /q "%VENV_DIR%"
  )
)
if not exist "%VENV_DIR%" (
  "%PYTHON_EXE%" -m venv "%VENV_DIR%"
)

set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
if not exist "%VENV_PY%" (
  echo Virtualenv python not found: %VENV_PY%
  popd
  exit /b 1
)
if not exist "%VENV_DIR%\pyvenv.cfg" (
  echo Virtualenv is missing pyvenv.cfg. Delete .venv and retry.
  popd
  exit /b 1
)

if not defined AAS_LOCAL_AGENT_TOKEN (
  set /p AAS_LOCAL_AGENT_TOKEN=Enter AAS_LOCAL_AGENT_TOKEN: 
)

if not defined AAS_LOCAL_AGENT_HOST set "AAS_LOCAL_AGENT_HOST=127.0.0.1"
if not defined AAS_LOCAL_AGENT_PORT set "AAS_LOCAL_AGENT_PORT=8031"
if not defined AAS_LOCAL_AGENT_TUNNEL_PROVIDER set "AAS_LOCAL_AGENT_TUNNEL_PROVIDER=ngrok"

if not exist "%ROOT%\logs" mkdir "%ROOT%\logs"

echo Installing dependencies: aiohttp fastapi uvicorn
"%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
"%VENV_PY%" -m pip install aiohttp fastapi uvicorn >nul 2>&1

echo Starting local agent host on http://%AAS_LOCAL_AGENT_HOST%:%AAS_LOCAL_AGENT_PORT%
start "AAS_LOCAL_AGENT" cmd /c "\"%VENV_PY%\" -m plugins.local_agent_host.cli serve --host %AAS_LOCAL_AGENT_HOST% --port %AAS_LOCAL_AGENT_PORT% > \"%ROOT%\logs\local_agent_host.log\" 2>&1"

set "READY="
for /L %%I in (1,1,30) do (
  "%VENV_PY%" -m plugins.local_agent_host.cli info --host %AAS_LOCAL_AGENT_HOST% --port %AAS_LOCAL_AGENT_PORT% --token "%AAS_LOCAL_AGENT_TOKEN%" >nul 2>&1
  if not errorlevel 1 goto ready
  timeout /t 1 /nobreak >nul
)
goto not_ready
:ready
set "READY=1"
echo Local agent is ready.
goto after_ready
:not_ready
echo Local agent did not become ready in time. Tunnel start may fail.
:after_ready

echo Starting tunnel provider: %AAS_LOCAL_AGENT_TUNNEL_PROVIDER%
"%VENV_PY%" -m plugins.local_agent_host.cli tunnel-start --provider %AAS_LOCAL_AGENT_TUNNEL_PROVIDER% --host %AAS_LOCAL_AGENT_HOST% --port %AAS_LOCAL_AGENT_PORT% --token "%AAS_LOCAL_AGENT_TOKEN%" > "%ROOT%\logs\local_agent_tunnel.log" 2>&1

echo Tunnel status:
"%VENV_PY%" -m plugins.local_agent_host.cli tunnel-status --host %AAS_LOCAL_AGENT_HOST% --port %AAS_LOCAL_AGENT_PORT% --token "%AAS_LOCAL_AGENT_TOKEN%"

echo System info:
"%VENV_PY%" -m plugins.local_agent_host.cli info --host %AAS_LOCAL_AGENT_HOST% --port %AAS_LOCAL_AGENT_PORT% --token "%AAS_LOCAL_AGENT_TOKEN%"

echo Done. Share the tunnel public_url and token with me.
echo Logs: %ROOT%\logs\local_agent_host.log and %ROOT%\logs\local_agent_tunnel.log

pause
popd
endlocal
