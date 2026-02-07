param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$PidFile = ""
)

$ErrorActionPreference = "Stop"

if (-not $PidFile) {
    $PidFile = Join-Path $RepoPath "logs\merlin_streamer_background.pid"
}
if (-not (Test-Path $PidFile)) {
    Write-Host "PID file not found: $PidFile"
    return
}

$pid = (Get-Content $PidFile -ErrorAction Stop | Select-Object -First 1).Trim()
if (-not $pid) {
    Write-Host "PID file empty: $PidFile"
    return
}

try {
    $proc = Get-Process -Id $pid -ErrorAction Stop
} catch {
    Write-Host "Process not found for PID $pid"
    Remove-Item $PidFile -Force
    return
}

Stop-Process -Id $pid -Force
Remove-Item $PidFile -Force
Write-Host "Stopped streamer process $pid"
