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
$runId = "{0}_{1}" -f $runStamp, $PID
$runLogPath = Join-Path $logDir ("merlin_live_proof_suite_scheduler_{0}.log" -f $runId)
$runErrPath = Join-Path $logDir ("merlin_live_proof_suite_scheduler_{0}.stderr.log" -f $runId)
$singleRunMutexName = "Global\AAS_MerlinLiveProofSuiteScheduler"

if (-not (Test-Path $suiteScript)) {
    throw "Missing script: $suiteScript"
}

function Resolve-PythonHost {
    $repoCandidates = @(
        (Join-Path $projectRoot ".venv\Scripts\python.exe"),
        (Join-Path $projectRoot ".venv_win\Scripts\python.exe"),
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
    $localAppData = [Environment]::GetFolderPath("LocalApplicationData")
    $fallbacks = @(
        (Join-Path $localAppData "Programs\Python\Python313\python.exe"),
        (Join-Path $localAppData "Programs\Python\Python312\python.exe"),
        (Join-Path $localAppData "Programs\Python\Python311\python.exe")
    )
    foreach ($candidate in $fallbacks) {
        if (Test-Path $candidate) {
            return $candidate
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
            return $true
        } catch {
            Start-Sleep -Milliseconds 100
        }
    }
    Write-Warning "could not append scheduler index log line after retries: $Line"
    return $false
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
$startProcessArgLine = (
    "scripts/governance/run_merlin_live_proof_suite.py " +
    "--repo-root `"$projectRoot`" " +
    "--runtime-base-url `"$RuntimeBaseUrl`" " +
    "--hub-base-url `"$HubBaseUrl`" " +
    "--api-key `"$ApiKey`""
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
$mutex = New-Object System.Threading.Mutex($false, $singleRunMutexName)
$lockAcquired = $false
$finalExitCode = 0
try {
    try {
        $lockAcquired = $mutex.WaitOne(0)
    } catch {
        $lockAcquired = $false
    }

    if (-not $lockAcquired) {
        Write-IndexLog ("[{0}] merlin-live-proof-suite skip reason=lock-held mutex={1}" -f (Get-Date -Format s), $singleRunMutexName) | Out-Null
        $finalExitCode = 0
    } else {
        Rotate-Log -Path $logPath -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups

        Write-IndexLog ("[{0}] merlin-live-proof-suite start" -f (Get-Date -Format s)) | Out-Null
        Write-IndexLog ("[{0}] command: {1}" -f (Get-Date -Format s), $display) | Out-Null
        Write-IndexLog ("[{0}] run_log: {1}" -f (Get-Date -Format s), $runLogPath) | Out-Null

        $exitCode = 1
        try {
            if (Test-Path $runErrPath) {
                Remove-Item $runErrPath -Force -ErrorAction SilentlyContinue
            }
            $process = Start-Process `
                -FilePath $pythonHost `
                -ArgumentList $startProcessArgLine `
                -WorkingDirectory $projectRoot `
                -NoNewWindow `
                -PassThru `
                -Wait `
                -RedirectStandardOutput $runLogPath `
                -RedirectStandardError $runErrPath
            if ($null -ne $process) {
                $exitCode = [int]$process.ExitCode
            }

            if (Test-Path $runErrPath) {
                $stderrText = Get-Content -Path $runErrPath -Raw -ErrorAction SilentlyContinue
                if (-not [string]::IsNullOrWhiteSpace($stderrText)) {
                    Add-Content -Path $runLogPath -Value $stderrText -Encoding ascii -ErrorAction SilentlyContinue
                }
                Remove-Item $runErrPath -Force -ErrorAction SilentlyContinue
            }
        } catch {
            $message = $_.Exception.Message
            Set-Content -Path $runLogPath -Value ("scheduler runner exception: {0}`r`n" -f $message) -Encoding ascii -Force
            $exitCode = 1
        }

        Write-IndexLog ("[{0}] merlin-live-proof-suite done exit={1}" -f (Get-Date -Format s), $exitCode) | Out-Null
        $finalExitCode = $exitCode
    }
} finally {
    if ($lockAcquired) {
        try {
            $mutex.ReleaseMutex() | Out-Null
        } catch {
        }
    }
    if ($null -ne $mutex) {
        $mutex.Dispose()
    }
}

exit $finalExitCode
