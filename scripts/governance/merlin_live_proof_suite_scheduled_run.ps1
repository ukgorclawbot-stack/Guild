param(
    [string]$RuntimeBaseUrl = "http://127.0.0.1:8001",
    [string]$HubBaseUrl = "http://127.0.0.1:8000",
    [string]$ApiKey = "merlin-secret-key",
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
$suiteScript = Join-Path $projectRoot "scripts\governance\run_merlin_live_proof_suite.py"
$logDir = Join-Path $projectRoot "artifacts\automation"
$logPath = Join-Path $logDir "merlin_live_proof_suite_scheduler.log"
$runStamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runLogPath = Join-Path $logDir ("merlin_live_proof_suite_scheduler_{0}_{1}.log" -f $runStamp, $PID)

if (-not (Test-Path $suiteScript)) {
    throw "Missing script: $suiteScript"
}

function Resolve-PythonHost {
    $repoCandidates = @(
        (Join-Path $projectRoot ".venv\Scripts\python.exe"),
        (Join-Path $projectRoot ".venv_wsl\Scripts\python.exe")
    )
    foreach ($candidate in $repoCandidates) {
        if (Test-Path $candidate) {
            return $candidate
        }
    }

    $candidates = @("python3", "python", "py")
    foreach ($candidate in $candidates) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) {
            $source = $cmd.Source
            if ($source -match "\\WindowsApps\\python(3)?\.exe$") {
                continue
            }
            return $source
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

$args = @(
    "scripts/governance/run_merlin_live_proof_suite.py",
    "--repo-root",
    "$projectRoot",
    "--runtime-base-url",
    "$RuntimeBaseUrl",
    "--hub-base-url",
    "$HubBaseUrl",
    "--api-key",
    "$ApiKey"
)

if ($DryRun) {
    $display = "python3|python (auto) " + ($args -join " ")
    Write-Host "Dry-run: merlin live-proof suite scheduler run plan" -ForegroundColor Cyan
    Write-Host "  ProjectRoot: $projectRoot" -ForegroundColor Gray
    Write-Host "  RuntimeBaseUrl: $RuntimeBaseUrl" -ForegroundColor Gray
    Write-Host "  HubBaseUrl: $HubBaseUrl" -ForegroundColor Gray
    Write-Host "  Command: $display" -ForegroundColor Gray
    exit 0
}

$pythonHost = Resolve-PythonHost
$display = "$pythonHost " + ($args -join " ")

New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Rotate-Log -Path $logPath -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups

Write-IndexLog ("[{0}] merlin-live-proof-suite start" -f (Get-Date -Format s))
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

Write-IndexLog ("[{0}] merlin-live-proof-suite done exit={1}" -f (Get-Date -Format s), $exitCode)
exit $exitCode
