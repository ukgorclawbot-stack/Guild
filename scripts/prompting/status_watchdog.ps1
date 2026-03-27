$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queueDir = Join-Path $repoRoot "docs\planning\prompting\queue"
$pidPath = Join-Path $queueDir "WATCHDOG.pid"
$outPath = Join-Path $queueDir "WATCHDOG.out.log"
$errPath = Join-Path $queueDir "WATCHDOG.err.log"

if (-not (Test-Path $pidPath)) {
    Write-Host "Watchdog status: not running (pid file missing)."
    exit 0
}

$watchdogPid = (Get-Content $pidPath -Raw).Trim()
if (-not $watchdogPid) {
    Write-Host "Watchdog status: invalid pid file."
    exit 1
}

$proc = Get-Process -Id ([int]$watchdogPid) -ErrorAction SilentlyContinue
if ($proc) {
    Write-Host "Watchdog status: running (PID $watchdogPid)."
} else {
    Write-Host "Watchdog status: not running (stale pid $watchdogPid)."
}

Write-Host "PID file: $pidPath"
Write-Host "Stdout: $outPath"
Write-Host "Stderr: $errPath"
