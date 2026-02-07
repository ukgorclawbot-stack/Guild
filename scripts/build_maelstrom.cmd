@echo off
setlocal enabledelayedexpansion

set "ACTION=build"
set "CONFIG=Release"

:parse
if "%~1"=="" goto endparse
if /I "%~1"=="build" set "ACTION=build" & shift & goto parse
if /I "%~1"=="run" set "ACTION=run" & shift & goto parse
if /I "%~1"=="clean" set "ACTION=clean" & shift & goto parse
if /I "%~1"=="-c" goto setconfig
if /I "%~1"=="--config" goto setconfig
if /I "%~1"=="-h" goto usage
if /I "%~1"=="--help" goto usage
echo Unknown argument: %~1
goto usage

:setconfig
shift
if "%~1"=="" (
  echo Missing value for --config
  exit /b 1
)
set "CONFIG=%~1"
shift
goto parse

:endparse
set "ROOT=%~dp0.."
set "PROJECT=%ROOT%\Maelstrom\src\ProjectMaelstrom\ProjectMaelstrom.csproj"
if not exist "%PROJECT%" (
  echo Project not found: %PROJECT%
  exit /b 1
)

where dotnet >nul 2>&1
if %errorlevel%==0 (
  set "DOTNET=dotnet"
) else if exist "%USERPROFILE%\.dotnet\dotnet.exe" (
  set "DOTNET=%USERPROFILE%\.dotnet\dotnet.exe"
) else (
  echo dotnet not found. Install it or set DOTNET_ROOT.
  exit /b 1
)

if /I "%ACTION%"=="build" (
  "%DOTNET%" build "%PROJECT%" -c "%CONFIG%"
  exit /b %errorlevel%
)
if /I "%ACTION%"=="clean" (
  "%DOTNET%" clean "%PROJECT%" -c "%CONFIG%"
  exit /b %errorlevel%
)
if /I "%ACTION%"=="run" (
  "%DOTNET%" run --project "%PROJECT%" -c "%CONFIG%"
  exit /b %errorlevel%
)

:usage
echo Usage: scripts\build_maelstrom.cmd [build^|run^|clean] [--config ^<Release^|Debug^>]
exit /b 1
