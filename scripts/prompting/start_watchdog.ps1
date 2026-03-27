param(
    [int]$MinPending = 6,
    [int]$SleepSec = 20
)

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queueDir = Join-Path $repoRoot "docs\planning\prompting\queue"
$pidPath = Join-Path $queueDir "WATCHDOG.pid"
$outPath = Join-Path $queueDir "WATCHDOG.out.log"
$errPath = Join-Path $queueDir "WATCHDOG.err.log"

if (Test-Path $pidPath) {
    $existingWatchdogPid = (Get-Content $pidPath -Raw).Trim()
    if ($existingWatchdogPid -and (Get-Process -Id ([int]$existingWatchdogPid) -ErrorAction SilentlyContinue)) {
        Write-Host "Watchdog already running (PID $existingWatchdogPid)."
        exit 0
    }
    Remove-Item $pidPath -ErrorAction SilentlyContinue
}

$pythonExe = "python"
$scriptPath = Join-Path $repoRoot "scripts\prompting\watchdog_loop.py"
$args = "`"$scriptPath`" --min-pending $MinPending --sleep-sec $SleepSec"

$proc = Start-Process -FilePath $pythonExe -ArgumentList $args -WorkingDirectory $repoRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput $outPath -RedirectStandardError $errPath
$proc.Id | Set-Content $pidPath

Write-Host "Watchdog started. PID: $($proc.Id)"
Write-Host "PID file: $pidPath"
Write-Host "Stdout: $outPath"
Write-Host "Stderr: $errPath"
