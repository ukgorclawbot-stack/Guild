param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$PythonExe = "",
    [string[]]$EventsDir = @("artifacts/merlin/events", "artifacts/local_agent/logs"),
    [string]$IpcRoot = "artifacts/ipc",
    [string]$StateFile = "artifacts/merlin/datasets/merlin_stream_state.json",
    [double]$PollSec = 1.0,
    [switch]$FromStart,
    [switch]$ShowWindow
)

$ErrorActionPreference = "Stop"

function Test-PythonExe {
    param([string]$Path)
    if (-not $Path) { return $false }
    return (Test-Path $Path)
}

function Resolve-PythonExe {
    param([string]$RepoPath, [string]$ExplicitPath)
    if ($ExplicitPath) {
        if (Test-PythonExe $ExplicitPath) {
            return $ExplicitPath
        }
        throw "Python executable not found at $ExplicitPath"
    }

    $venv = Join-Path $RepoPath ".venv\Scripts\python.exe"
    if (Test-PythonExe $venv) {
        return $venv
    }

    $localPythonRoot = Join-Path $env:LocalAppData "Programs\Python"
    if (Test-Path $localPythonRoot) {
        $candidates = Get-ChildItem -Path $localPythonRoot -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^Python3' } |
            Sort-Object -Property Name -Descending
        foreach ($candidate in $candidates) {
            $exe = Join-Path $candidate.FullName "python.exe"
            if (Test-PythonExe $exe) {
                return $exe
            }
        }
    }

    throw "Python executable not found. Provide -PythonExe or create .venv."
}

$PythonExe = Resolve-PythonExe -RepoPath $RepoPath -ExplicitPath $PythonExe

$logsPath = Join-Path $RepoPath "logs"
if (-not (Test-Path $logsPath)) {
    New-Item -ItemType Directory -Path $logsPath -Force | Out-Null
}

$outLogFile = Join-Path $logsPath "merlin_streamer_background.out.log"
$errLogFile = Join-Path $logsPath "merlin_streamer_background.err.log"
$pidFile = Join-Path $logsPath "merlin_streamer_background.pid"

$argsList = @("tools\merlin_session_streamer.py")
foreach ($dir in $EventsDir) {
    $argsList += @("--events-dir", $dir)
}
$argsList += @("--ipc-root", $IpcRoot, "--poll-sec", $PollSec, "--state-file", $StateFile)
if ($FromStart) {
    $argsList += "--from-start"
}

$quotedArgs = $argsList | ForEach-Object {
    if ($_ -match "\s") { '"' + $_ + '"' } else { $_ }
}
$argString = $quotedArgs -join " "

$startInfo = @{
    FilePath = $PythonExe
    ArgumentList = $argString
    WorkingDirectory = $RepoPath
    RedirectStandardOutput = $outLogFile
    RedirectStandardError = $errLogFile
    PassThru = $true
}
if (-not $ShowWindow) {
    $startInfo["WindowStyle"] = "Hidden"
}

$process = Start-Process @startInfo
$process.Id | Out-File -FilePath $pidFile -Encoding ascii -Force

Write-Host "Streamer started (PID $($process.Id))."
Write-Host "Stdout: $outLogFile"
Write-Host "Stderr: $errLogFile"
$stopScript = Join-Path $RepoPath "scripts\windows\stop_merlin_streamer_background.ps1"
Write-Host "Stop with: powershell -ExecutionPolicy Bypass -File $stopScript"
