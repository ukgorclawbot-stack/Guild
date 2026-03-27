param(
    [string]$MerlinBaseUrl = "http://localhost:8001",
    [string]$MerlinApiKey = "merlin-secret-key",
    [switch]$NoAutoStartMerlin,
    [switch]$VerifyReadOnlyBranch,
    [switch]$DisableMetricsOnMerlinStart,
    [switch]$FailFast,
    [double]$QueuePressureHighThreshold = 0.70,
    [double]$QueuePressureCriticalThreshold = 0.85,
    [switch]$DryRun,
    [int]$MaxLogMB = 15,
    [int]$MaxLogBackups = 6
)

$ErrorActionPreference = "Stop"

if ($MaxLogMB -lt 1) {
    throw "MaxLogMB must be >= 1"
}
if ($MaxLogBackups -lt 0) {
    throw "MaxLogBackups must be >= 0"
}
if ($QueuePressureHighThreshold -lt 0 -or $QueuePressureHighThreshold -gt 1) {
    throw "QueuePressureHighThreshold must be in [0,1]"
}
if ($QueuePressureCriticalThreshold -lt 0 -or $QueuePressureCriticalThreshold -gt 1) {
    throw "QueuePressureCriticalThreshold must be in [0,1]"
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent (Split-Path -Parent $scriptDir)
$cycleScript = Join-Path $scriptDir "run_autonomy_cycle.py"
$logDir = Join-Path $projectRoot "artifacts\automation"
$logPath = Join-Path $logDir "autonomy_cycle_scheduler.log"
$latestNonZeroPath = Join-Path $logDir "autonomy_cycle_scheduler_latest_nonzero.json"
$runStamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runLogPath = Join-Path $logDir ("autonomy_cycle_scheduler_{0}_{1}.log" -f $runStamp, $PID)

if (-not (Test-Path $cycleScript)) {
    throw "Missing script: $cycleScript"
}

function Resolve-PythonHost {
    $candidates = @("python3", "python")
    foreach ($candidate in $candidates) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) {
            return $cmd.Source
        }
    }
    throw "No python host found (python3/python)."
}

function Rotate-Log {
    param(
        [string]$Path,
        [int]$MaxMb,
        [int]$MaxBackups
    )

    if (-not (Test-Path $Path)) {
        return
    }

    $item = Get-Item $Path -ErrorAction SilentlyContinue
    if (-not $item) {
        return
    }

    $sizeMb = [math]::Round(($item.Length / 1MB), 2)
    if ($sizeMb -lt $MaxMb) {
        return
    }

    if ($MaxBackups -eq 0) {
        Remove-Item $Path -Force -ErrorAction SilentlyContinue
        return
    }

    $oldest = "$Path.$MaxBackups"
    if (Test-Path $oldest) {
        Remove-Item $oldest -Force -ErrorAction SilentlyContinue
    }

    for ($i = $MaxBackups - 1; $i -ge 1; $i--) {
        $src = "$Path.$i"
        $dst = "$Path." + ($i + 1)
        if (Test-Path $src) {
            Move-Item $src $dst -Force -ErrorAction SilentlyContinue
        }
    }

    Move-Item $Path "$Path.1" -Force -ErrorAction SilentlyContinue
}

function Write-IndexLog {
    param([string]$Line)

    for ($i = 0; $i -lt 20; $i++) {
        try {
            Add-Content -Path $logPath -Value $Line -Encoding ascii -ErrorAction Stop
            return
        } catch {
            Start-Sleep -Milliseconds 100
        }
    }
}

function Write-LatestNonZeroSummary {
    param(
        [int]$ExitCode,
        [string]$Command
    )

    if ($ExitCode -eq 0) {
        return
    }

    $payload = [ordered]@{
        generatedUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        command = $Command
        exitCode = $ExitCode
        runLog = $runLogPath
    }
    ($payload | ConvertTo-Json -Depth 5) | Out-File -FilePath $latestNonZeroPath -Encoding utf8 -Force
    Write-IndexLog ("[{0}] latest_nonzero_summary: {1}" -f (Get-Date -Format s), $latestNonZeroPath)
}

New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Rotate-Log -Path $logPath -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups

$pythonHost = Resolve-PythonHost
$args = @(
    "$cycleScript",
    "--repo-root", "$projectRoot",
    "--status-out", "artifacts/diagnostics/autonomy_cycle_status.json",
    "--escalation-out", "artifacts/guild/intake/autonomy_cycle_escalation_latest.json",
    "--merlin-base-url", "$MerlinBaseUrl",
    "--merlin-api-key", "$MerlinApiKey",
    "--queue-pressure-high-threshold", "$QueuePressureHighThreshold",
    "--queue-pressure-critical-threshold", "$QueuePressureCriticalThreshold"
)

if (-not $NoAutoStartMerlin) {
    $args += "--auto-start-merlin"
}
if ($VerifyReadOnlyBranch) {
    $args += "--verify-read-only-branch"
}
if ($DisableMetricsOnMerlinStart) {
    $args += "--disable-metrics-on-merlin-start"
}
if ($FailFast) {
    $args += "--fail-fast"
}

$display = "$pythonHost " + ($args -join " ")

if ($DryRun) {
    Write-Host "Dry-run: autonomy cycle scheduler command" -ForegroundColor Cyan
    Write-Host "  $display" -ForegroundColor Gray
    exit 0
}

Write-IndexLog ("[{0}] autonomy-cycle-scheduler start" -f (Get-Date -Format s))
Write-IndexLog ("[{0}] command: {1}" -f (Get-Date -Format s), $display)
Write-IndexLog ("[{0}] run_log: {1}" -f (Get-Date -Format s), $runLogPath)

$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$exitCode = 1
try {
    & $pythonHost @args 2>&1 | Out-File -FilePath $runLogPath -Append -Encoding ascii
    if ($null -ne $LASTEXITCODE) {
        $exitCode = [int]$LASTEXITCODE
    }
} finally {
    $ErrorActionPreference = $previousErrorActionPreference
}

Write-LatestNonZeroSummary -ExitCode $exitCode -Command $display
Write-IndexLog ("[{0}] autonomy-cycle-scheduler done exit={1}" -f (Get-Date -Format s), $exitCode)
exit $exitCode
