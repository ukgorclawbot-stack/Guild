param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$PythonExe = "",
    [string[]]$EventsDir = @("artifacts/merlin/events", "artifacts/local_agent/logs"),
    [string]$IpcRoot = "artifacts/ipc",
    [string]$StateFile = "artifacts/merlin/datasets/merlin_stream_state.json",
    [double]$PollSec = 1.0,
    [switch]$FromStart,
    [switch]$Once
)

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

$logFile = Join-Path $logsPath "merlin_streamer_task.log"

$argsList = @("tools\merlin_session_streamer.py")
foreach ($dir in $EventsDir) {
    $argsList += @("--events-dir", $dir)
}
$argsList += @("--ipc-root", $IpcRoot, "--poll-sec", $PollSec, "--state-file", $StateFile)
if ($FromStart) {
    $argsList += "--from-start"
}
if ($Once) {
    $argsList += "--once"
}

Push-Location $RepoPath
try {
    & $PythonExe @argsList 2>&1 | Out-File -FilePath $logFile -Append -Encoding utf8
} finally {
    Pop-Location
}
