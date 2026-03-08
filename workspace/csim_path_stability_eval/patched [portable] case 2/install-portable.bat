@echo off
setlocal

set "ROOT=%~dp0"
set "DESKTOP=%USERPROFILE%\Desktop"
set "TARGET=%ROOT%run-circuit-simulator.bat"
set "SHORTCUT=%DESKTOP%\Circuit Simulator.lnk"

if not exist "%TARGET%" (
  echo Missing launcher: %TARGET%
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut('%SHORTCUT%'); $s.TargetPath='%TARGET%'; $s.WorkingDirectory='%ROOT%'; $s.Description='Circuit Simulator'; $s.Save()"

echo Installed desktop shortcut:
echo %SHORTCUT%
pause
exit /b 0
