param(
    [ValidateSet("auto", "always", "never")]
    [string]$DbWriteMode = "auto",
    [switch]$DryRun,
    [int]$MaxLogMB = 10,
    [int]$MaxLogBackups = 5
)

$ErrorActionPreference = "Stop"

if ($MaxLogMB -lt 1) {
    throw "MaxLogMB must be >= 1"
}
if ($MaxLogBackups -lt 0) {
    throw "MaxLogBackups must be >= 0"
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent (Split-Path -Parent $scriptDir)
$syncScript = Join-Path $projectRoot "scripts\build_library_dependency_mirror.py"
$logDir = Join-Path $projectRoot "artifacts\automation"
$logPath = Join-Path $logDir "library_dependency_mirror_scheduler.log"
$runStamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runLogPath = Join-Path $logDir ("library_dependency_mirror_scheduler_{0}_{1}.log" -f $runStamp, $PID)

if (-not (Test-Path $syncScript)) {
    throw "Missing script: $syncScript"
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

New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Rotate-Log -Path $logPath -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups

$pythonHost = Resolve-PythonHost
$args = @(
    "scripts/build_library_dependency_mirror.py",
    "--repo-root",
    "$projectRoot",
    "--db-write-mode",
    "$DbWriteMode"
)
if ($DryRun) {
    $args += "--dry-run"
}

$display = "$pythonHost " + ($args -join " ")
Write-IndexLog ("[{0}] dep-mirror-scheduler start" -f (Get-Date -Format s))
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

Write-IndexLog ("[{0}] dep-mirror-scheduler done exit={1}" -f (Get-Date -Format s), $exitCode)
exit $exitCode
