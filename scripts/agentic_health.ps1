param(
    [int]$MaxStatusAgeMinutes = 20,
    [int]$MaxRepoScope = 8,
    [switch]$StrictRepoAllowlist,
    [switch]$SkipRepoScopeCheck,
    [switch]$Json,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir

$statusFile = Join-Path $projectRoot "artifacts\agentic_resource_status.json"
$envelopeFile = Join-Path $projectRoot "artifacts\agent_session_envelope.json"
$rgPidFile = Join-Path $projectRoot "artifacts\rg_governor.pid"
$lmPidFile = Join-Path $projectRoot "artifacts\lm_memory_guard.pid"
$watchPidFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.pid"
$watchGuardPidFile = Join-Path $projectRoot "artifacts\agentic_auto_watch_guard.pid"
$watchStateFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.state.json"
$repoScopeValidator = Join-Path $projectRoot "scripts\workspace\validate_repo_scope.py"
$repoRegistry = Join-Path $projectRoot "config\workspace\repos.txt"
$repoScopeReport = Join-Path $projectRoot "artifacts\diagnostics\repo_scope_validation_health.json"

function Get-RunningFromPidFile {
    param([string]$PidFile)

    if (-not (Test-Path $PidFile)) {
        return $false
    }

    $pidValue = Get-Content $PidFile -ErrorAction SilentlyContinue
    if (-not $pidValue) {
        return $false
    }

    $proc = Get-Process -Id $pidValue -ErrorAction SilentlyContinue
    return $null -ne $proc
}

function Parse-NullableDouble {
    param([string]$Value)

    if (-not $Value) {
        return $null
    }

    $parsed = 0.0
    if ([double]::TryParse($Value, [ref]$parsed)) {
        return [math]::Round($parsed, 2)
    }
    return $null
}

function Invoke-PythonCommand {
    param(
        [string]$PythonBin,
        [string[]]$Arguments,
        [switch]$QuietOutput
    )

    $stdoutPath = [System.IO.Path]::GetTempFileName()
    $stderrPath = [System.IO.Path]::GetTempFileName()
    $escapedArgs = @()
    foreach ($arg in $Arguments) {
        if ($null -eq $arg) {
            continue
        }
        $text = [string]$arg
        if ($text -match '[\s"]') {
            $text = '"' + ($text.Replace('"', '\"')) + '"'
        }
        $escapedArgs += $text
    }
    $argumentLine = ($escapedArgs -join " ")

    try {
        $proc = Start-Process `
            -FilePath $PythonBin `
            -ArgumentList $argumentLine `
            -NoNewWindow `
            -Wait `
            -PassThru `
            -RedirectStandardOutput $stdoutPath `
            -RedirectStandardError $stderrPath `
            -ErrorAction Stop

        if (-not $QuietOutput) {
            $stdout = Get-Content -LiteralPath $stdoutPath -Raw -ErrorAction SilentlyContinue
            $stderr = Get-Content -LiteralPath $stderrPath -Raw -ErrorAction SilentlyContinue
            if ($stdout) {
                Write-Host $stdout.TrimEnd()
            }
            if ($stderr) {
                Write-Host $stderr.TrimEnd()
            }
        }

        return [int]$proc.ExitCode
    } catch {
        if (-not $QuietOutput) {
            Write-Host "[warn] failed to run python command: $($_.Exception.Message)" -ForegroundColor Yellow
        }
        return 9009
    } finally {
        Remove-Item -LiteralPath $stdoutPath -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $stderrPath -ErrorAction SilentlyContinue
    }
}

function Test-PythonBinary {
    param([string]$PythonBin)
    $exitCode = Invoke-PythonCommand -PythonBin $PythonBin -Arguments @("--version") -QuietOutput
    return ($exitCode -eq 0)
}

function Resolve-PythonBinary {
    param([string]$RepoRootPath)

    $candidates = @(
        (Join-Path $RepoRootPath ".venv\Scripts\python.exe"),
        (Join-Path $RepoRootPath ".venv_win\Scripts\python.exe"),
        (Join-Path $RepoRootPath ".venv-local-agent\Scripts\python.exe"),
        "python",
        "python.exe",
        "py",
        "py.exe"
    )

    foreach ($candidate in $candidates) {
        $resolved = $null
        if (Test-Path $candidate) {
            $resolved = (Resolve-Path -LiteralPath $candidate -ErrorAction SilentlyContinue).Path
        } else {
            $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
            if ($cmd) {
                $resolved = $cmd.Source
            }
        }

        if (-not $resolved) {
            continue
        }

        if (Test-PythonBinary -PythonBin $resolved) {
            return $resolved
        }
    }

    return $null
}

$issues = New-Object System.Collections.Generic.List[string]

$rgRunning = Get-RunningFromPidFile -PidFile $rgPidFile
$lmRunning = Get-RunningFromPidFile -PidFile $lmPidFile
$watchRunning = Get-RunningFromPidFile -PidFile $watchPidFile
$watchGuardRunning = Get-RunningFromPidFile -PidFile $watchGuardPidFile

if (-not $rgRunning) {
    [void]$issues.Add("rg governor not running")
}

if (-not $watchRunning) {
    [void]$issues.Add("adaptive watch manager not running")
}

$status = $null
if (Test-Path $statusFile) {
    try {
        $status = Get-Content $statusFile -Raw | ConvertFrom-Json
    } catch {
        [void]$issues.Add("status file unreadable")
    }
} else {
    [void]$issues.Add("status file missing")
}

$envelope = $null
if (Test-Path $envelopeFile) {
    try {
        $envelope = Get-Content $envelopeFile -Raw | ConvertFrom-Json
    } catch {
        [void]$issues.Add("session envelope unreadable")
    }
} else {
    [void]$issues.Add("session envelope missing")
}

$sessionTag = if ($status -and $status.session_tag) { [string]$status.session_tag } else { "unknown" }
$route = if ($status -and $status.route_status) { [string]$status.route_status } else { "unknown" }
$reason = if ($status -and $status.route_reason) { [string]$status.route_reason } else { "unknown" }
$model = if ($status -and $status.openai_model) { [string]$status.openai_model } else { $env:OPENAI_MODEL }

if ($sessionTag -ne "cloud-first" -and -not $lmRunning) {
    [void]$issues.Add("LM memory guard not running")
}

if ($status -and $status.timestamp) {
    $stamp = [datetime]::MinValue
    if ([datetime]::TryParse([string]$status.timestamp, [ref]$stamp)) {
        $ageMinutes = [math]::Round(((Get-Date) - $stamp).TotalMinutes, 2)
        if ($ageMinutes -gt $MaxStatusAgeMinutes) {
            [void]$issues.Add("status is stale (${ageMinutes}m old)")
        }
    }
}

$cpu = if ($status) { Parse-NullableDouble -Value ([string]$status.route_cpu) } else { $null }
$mem = if ($status) { Parse-NullableDouble -Value ([string]$status.route_memory) } else { $null }
$gpu = if ($status) { Parse-NullableDouble -Value ([string]$status.route_gpu) } else { $null }
$gpuMem = if ($status) { Parse-NullableDouble -Value ([string]$status.route_gpu_memory) } else { $null }
$ideCpu = if ($envelope -and $envelope.metrics) { Parse-NullableDouble -Value ([string]$envelope.metrics.ide_cpu_percent) } else { $null }
$watchNextPoll = $null
$watchAutoTuneActive = $null
$watchAutoTuneSamples = $null
$watchAutoTuneMinSamples = $null
$watchAutoTuneWarming = $null
$watchAutoTuneWarmRemaining = $null
if (Test-Path $watchStateFile) {
    try {
        $watchState = Get-Content $watchStateFile -Raw | ConvertFrom-Json
        $watchNextPoll = Parse-NullableDouble -Value ([string]$watchState.poll_next_seconds)
        if ($null -ne $watchState.auto_tune_active) {
            $watchAutoTuneActive = [bool]$watchState.auto_tune_active
        }
        $watchAutoTuneSamples = Parse-NullableDouble -Value ([string]$watchState.auto_tune_history_samples)
        $watchAutoTuneMinSamples = Parse-NullableDouble -Value ([string]$watchState.auto_tune_min_samples)
        if ($null -ne $watchState.auto_tune_warming) {
            $watchAutoTuneWarming = [bool]$watchState.auto_tune_warming
        }
        if ($watchAutoTuneSamples -ne $null -and $watchAutoTuneMinSamples -ne $null) {
            $watchAutoTuneWarmRemaining = [math]::Max(0, [int]$watchAutoTuneMinSamples - [int]$watchAutoTuneSamples)
        }
    } catch {
    }
}

$repoScopeStatus = "unchecked"
$repoScopeRepoCount = $null
$repoScopeOk = $null
$repoScopeMode = if ($StrictRepoAllowlist) { "allowlist" } else { "count-only" }
if (-not $SkipRepoScopeCheck) {
    if (-not (Test-Path $repoScopeValidator)) {
        $repoScopeStatus = "validator-missing"
        [void]$issues.Add("repo scope validator missing")
    } else {
        $pythonBin = Resolve-PythonBinary -RepoRootPath $projectRoot
        if (-not $pythonBin) {
            $repoScopeStatus = "python-unavailable"
            [void]$issues.Add("repo scope validation unavailable (python missing)")
        } else {
            $scopeArgs = @(
                $repoScopeValidator,
                "--repo-root", $projectRoot,
                "--repos-file", $repoRegistry,
                "--require-primary",
                "--max-repos", "$MaxRepoScope"
            )
            if (-not $StrictRepoAllowlist) {
                $scopeArgs += "--allow-any"
            }
            $scopeArgs += @("--json-out", $repoScopeReport)

            $scopeExitCode = Invoke-PythonCommand -PythonBin $pythonBin -Arguments $scopeArgs -QuietOutput

            if (Test-Path $repoScopeReport) {
                try {
                    $scopePayload = Get-Content $repoScopeReport -Raw | ConvertFrom-Json
                    $repoScopeOk = [bool]$scopePayload.ok
                    if ($scopePayload.repos) {
                        $repoScopeRepoCount = @($scopePayload.repos).Count
                    }
                } catch {
                }
            }

            if ($scopeExitCode -eq 0) {
                $repoScopeStatus = "ok"
            } else {
                $repoScopeStatus = "failed"
                [void]$issues.Add("repo scope check failed (mode=$repoScopeMode max_repos=$MaxRepoScope)")
            }
        }
    }
} else {
    $repoScopeStatus = "skipped"
}

$state = if ($issues.Count -eq 0) { "GREEN" } else { "NEEDS_ACTION" }

$summary = "AAS_HEALTH $state route=$route reason=$reason scope=$repoScopeStatus scope_mode=$repoScopeMode repo_count=$repoScopeRepoCount max_repos=$MaxRepoScope rg=$(if ($rgRunning) { 'up' } else { 'down' }) lm=$(if ($lmRunning) { 'up' } else { 'down' }) watch=$(if ($watchRunning) { 'up' } else { 'down' }) guard=$(if ($watchGuardRunning) { 'up' } else { 'down' }) next_poll_s=$watchNextPoll tune=${watchAutoTuneActive}(${watchAutoTuneSamples}/${watchAutoTuneMinSamples}) warm=$watchAutoTuneWarming remain=$watchAutoTuneWarmRemaining model=$model cpu=$cpu mem=$mem gpu=$gpu/$gpuMem ide=$ideCpu"

if ($Json) {
    $payload = [pscustomobject]@{
        state = $state
        summary = $summary
        route = $route
        reason = $reason
        model = $model
        session_tag = $sessionTag
        repo_scope = [pscustomobject]@{
            status = $repoScopeStatus
            mode = $repoScopeMode
            ok = $repoScopeOk
            repo_count = $repoScopeRepoCount
            max_repos = $MaxRepoScope
            report = $repoScopeReport
        }
        guards = [pscustomobject]@{
            rg_governor = $rgRunning
            lm_memory_guard = $lmRunning
            adaptive_watch = $watchRunning
            adaptive_watch_guard = $watchGuardRunning
        }
        metrics = [pscustomobject]@{
            cpu_percent = $cpu
            memory_percent = $mem
            gpu_percent = $gpu
            gpu_memory_percent = $gpuMem
            ide_cpu_percent = $ideCpu
            watch_next_poll_seconds = $watchNextPoll
            watch_auto_tune_active = $watchAutoTuneActive
            watch_auto_tune_samples = $watchAutoTuneSamples
            watch_auto_tune_min_samples = $watchAutoTuneMinSamples
            watch_auto_tune_warming = $watchAutoTuneWarming
            watch_auto_tune_warm_remaining_samples = $watchAutoTuneWarmRemaining
        }
        issues = $issues
    }
    $payload | ConvertTo-Json -Depth 6
    exit 0
}

if ($Quiet) {
    Write-Output $summary
    exit 0
}

if ($state -eq "GREEN") {
    Write-Host $summary -ForegroundColor Green
} else {
    Write-Host $summary -ForegroundColor Yellow
    foreach ($issue in $issues) {
        Write-Host "- $issue" -ForegroundColor Yellow
    }
}
