param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$PythonExe = "",
    [string]$PluginId = "",
    [switch]$Auto,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"

if (-not $PythonExe) {
    $PythonExe = Join-Path $RepoPath ".venv\Scripts\python.exe"
}
if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found at $PythonExe. Provide -PythonExe or create .venv."
}

$logsPath = Join-Path $RepoPath "logs"
if (-not (Test-Path $logsPath)) {
    New-Item -ItemType Directory -Path $logsPath -Force | Out-Null
}

$logFile = Join-Path $logsPath "plugin_updates.log"

$argsList = @("scripts\plugin_cli.py")
if ($CheckOnly) {
    $argsList += "updates"
} else {
    $argsList += "update"
}
if ($PluginId) {
    $argsList += $PluginId
}
if ($Auto) {
    $argsList += "--auto"
}

Push-Location $RepoPath
try {
    & $PythonExe @argsList 2>&1 | Out-File -FilePath $logFile -Append -Encoding utf8
} finally {
    Pop-Location
}
