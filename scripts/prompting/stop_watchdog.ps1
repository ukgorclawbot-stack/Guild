$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queueDir = Join-Path $repoRoot "docs\planning\prompting\queue"
$pidPath = Join-Path $queueDir "WATCHDOG.pid"

if (-not (Test-Path $pidPath)) {
    Write-Host "Watchdog already stopped (no pid file)."
    exit 0
}

$watchdogPid = (Get-Content $pidPath -Raw).Trim()
if ($watchdogPid) {
    $proc = Get-Process -Id ([int]$watchdogPid) -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-Process -Id ([int]$watchdogPid) -Force
        Write-Host "Stopped watchdog PID $watchdogPid"
    } else {
        Write-Host "No process found for PID $watchdogPid"
    }
}

Remove-Item $pidPath -ErrorAction SilentlyContinue
Write-Host "Watchdog stopped."
