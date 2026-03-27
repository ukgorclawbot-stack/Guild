param(
    [switch]$Json,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir

$statusFile = Join-Path $projectRoot "artifacts\agentic_resource_status.json"
$watchStateFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.state.json"
$envelopeFile = Join-Path $projectRoot "artifacts\agent_session_envelope.json"
$failureCacheFile = Join-Path $projectRoot "artifacts\lmstudio_load_target_failures.json"
$repoScopeReportFile = Join-Path $projectRoot "artifacts\diagnostics\repo_scope_validation_health.json"
$rgPidFile = Join-Path $projectRoot "artifacts\rg_governor.pid"
$lmPidFile = Join-Path $projectRoot "artifacts\lm_memory_guard.pid"
$watchPidFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.pid"
$watchGuardPidFile = Join-Path $projectRoot "artifacts\agentic_auto_watch_guard.pid"

function Load-JsonObject {
    param([string]$Path)

    if (-not (Test-Path $Path)) {
        return $null
    }

    try {
        return Get-Content $Path -Raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        return $null
    }
}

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

function Get-PidFromPidFile {
    param([string]$PidFile)

    if (-not (Test-Path $PidFile)) {
        return $null
    }

    $pidValue = Get-Content $PidFile -ErrorAction SilentlyContinue
    if (-not $pidValue) {
        return $null
    }

    $parsed = 0
    if ([int]::TryParse([string]$pidValue, [ref]$parsed)) {
        return $parsed
    }
    return $null
}

function Parse-NullableDouble {
    param([object]$Value)

    if ($null -eq $Value) {
        return $null
    }

    $parsed = 0.0
    if ([double]::TryParse([string]$Value, [ref]$parsed)) {
        return [math]::Round($parsed, 2)
    }
    return $null
}

$status = Load-JsonObject -Path $statusFile
$watchState = Load-JsonObject -Path $watchStateFile
$envelope = Load-JsonObject -Path $envelopeFile
$failureCache = Load-JsonObject -Path $failureCacheFile
$repoScopeReport = Load-JsonObject -Path $repoScopeReportFile

$rgRunning = Get-RunningFromPidFile -PidFile $rgPidFile
$lmRunning = Get-RunningFromPidFile -PidFile $lmPidFile
$watchRunning = Get-RunningFromPidFile -PidFile $watchPidFile
$watchGuardRunning = Get-RunningFromPidFile -PidFile $watchGuardPidFile
$rgPid = Get-PidFromPidFile -PidFile $rgPidFile
$lmPid = Get-PidFromPidFile -PidFile $lmPidFile
$watchPid = Get-PidFromPidFile -PidFile $watchPidFile
$watchGuardPid = Get-PidFromPidFile -PidFile $watchGuardPidFile

$route = if ($status -and $status.route_status) { [string]$status.route_status } else { "unknown" }
$reason = if ($status -and $status.route_reason) { [string]$status.route_reason } else { "unknown" }
$sessionTag = if ($status -and $status.session_tag) { [string]$status.session_tag } else { "unknown" }
$model = if ($status -and $status.openai_model) { [string]$status.openai_model } else { $env:OPENAI_MODEL }
$preferLocal = if ($status -and $status.prefer_local -ne $null) { [bool]$status.prefer_local } else { $null }

$generatedAt = Get-Date
$statusAgeMinutes = $null
if ($status -and $status.timestamp) {
    $statusStamp = [datetime]::MinValue
    if ([datetime]::TryParse([string]$status.timestamp, [ref]$statusStamp)) {
        $statusAgeMinutes = [math]::Round(($generatedAt - $statusStamp).TotalMinutes, 2)
    }
}

$cpu = if ($status) { Parse-NullableDouble -Value $status.route_cpu } else { $null }
$mem = if ($status) { Parse-NullableDouble -Value $status.route_memory } else { $null }
$gpu = if ($status) { Parse-NullableDouble -Value $status.route_gpu } else { $null }
$gpuMem = if ($status) { Parse-NullableDouble -Value $status.route_gpu_memory } else { $null }
$ideCpu = if ($envelope -and $envelope.metrics) { Parse-NullableDouble -Value $envelope.metrics.ide_cpu_percent } else { $null }
$focusWindowActive = if ($watchState -and $watchState.metrics -and $watchState.metrics.focus_window_active -ne $null) {
    [bool]$watchState.metrics.focus_window_active
} elseif ($envelope -and $envelope.resource_mode -and $envelope.resource_mode.focus_window_active -ne $null) {
    [bool]$envelope.resource_mode.focus_window_active
} else {
    $null
}
$gpuOffloadIntent = if ($watchState -and $watchState.metrics) {
    Parse-NullableDouble -Value $watchState.metrics.gpu_offload_intent
} elseif ($envelope -and $envelope.resource_mode) {
    Parse-NullableDouble -Value $envelope.resource_mode.gpu_offload_intent
} else {
    $null
}

$watchNextPoll = if ($watchState) { Parse-NullableDouble -Value $watchState.poll_next_seconds } else { $null }
$watchAdaptivePolling = if ($watchState -and $watchState.adaptive_polling -ne $null) { [bool]$watchState.adaptive_polling } else { $null }
$watchPollDefault = if ($watchState) { Parse-NullableDouble -Value $watchState.poll_default_seconds } else { $null }
$watchPollMin = if ($watchState) { Parse-NullableDouble -Value $watchState.poll_min_seconds } else { $null }
$watchPollMax = if ($watchState) { Parse-NullableDouble -Value $watchState.poll_max_seconds } else { $null }
$watchTuneActive = if ($watchState -and $watchState.auto_tune_active -ne $null) { [bool]$watchState.auto_tune_active } else { $null }
$watchTuneSamples = if ($watchState) { Parse-NullableDouble -Value $watchState.auto_tune_history_samples } else { $null }
$watchTuneMin = if ($watchState) { Parse-NullableDouble -Value $watchState.auto_tune_min_samples } else { $null }
$watchTuneWarming = if ($watchState -and $watchState.auto_tune_warming -ne $null) { [bool]$watchState.auto_tune_warming } else { $null }
$watchTuneWarmRemaining = if ($watchTuneSamples -ne $null -and $watchTuneMin -ne $null) {
    [math]::Max(0, [int]$watchTuneMin - [int]$watchTuneSamples)
} else {
    $null
}
$watchPressureCpu = if ($watchState) { Parse-NullableDouble -Value $watchState.pressure_cpu_pct } else { $null }
$watchPressureMem = if ($watchState) { Parse-NullableDouble -Value $watchState.pressure_memory_pct } else { $null }
$watchPressureIntent = if ($watchState) { Parse-NullableDouble -Value $watchState.pressure_gpu_offload_intent } else { $null }
$watchPressureCpuBase = if ($watchState) { Parse-NullableDouble -Value $watchState.pressure_cpu_pct_base } else { $null }
$watchPressureMemBase = if ($watchState) { Parse-NullableDouble -Value $watchState.pressure_memory_pct_base } else { $null }
$watchPressureIntentBase = if ($watchState) { Parse-NullableDouble -Value $watchState.pressure_gpu_offload_intent_base } else { $null }

$repoScopeStatus = "unknown"
$repoScopeOk = $null
$repoScopeRepoCount = $null
$repoScopeMaxRepos = $null
$repoScopeAllowAny = $null
$repoScopeWarnings = 0
$repoScopeErrors = 0
if ($repoScopeReport) {
    if ($repoScopeReport.ok -ne $null) {
        $repoScopeOk = [bool]$repoScopeReport.ok
        $repoScopeStatus = if ($repoScopeOk) { "ok" } else { "failed" }
    }
    if ($repoScopeReport.repos) {
        $repoScopeRepoCount = @($repoScopeReport.repos).Count
    }
    $repoScopeMaxRepos = Parse-NullableDouble -Value $repoScopeReport.max_repos
    if ($repoScopeReport.allow_any -ne $null) {
        $repoScopeAllowAny = [bool]$repoScopeReport.allow_any
    }
    if ($repoScopeReport.warnings) {
        $repoScopeWarnings = @($repoScopeReport.warnings).Count
    }
    if ($repoScopeReport.errors) {
        $repoScopeErrors = @($repoScopeReport.errors).Count
    }
}

$failureEntries = New-Object System.Collections.Generic.List[object]
if ($failureCache -and $failureCache.models) {
    foreach ($modelProp in $failureCache.models.PSObject.Properties) {
        $modelKey = [string]$modelProp.Name
        $targetsNode = $modelProp.Value
        if (-not $targetsNode) {
            continue
        }
        foreach ($targetProp in $targetsNode.PSObject.Properties) {
            $entry = $targetProp.Value
            $failureEntries.Add([pscustomobject]@{
                model = $modelKey
                target = if ($entry.target) { [string]$entry.target } else { [string]$targetProp.Name }
                failures = if ($entry.failures) { [int]$entry.failures } else { 0 }
                last_failure = if ($entry.last_failure) { [string]$entry.last_failure } else { $null }
            })
        }
    }
}

$failureTop = @($failureEntries | Sort-Object -Property @{Expression = "failures"; Descending = $true}, @{Expression = "last_failure"; Descending = $true} | Select-Object -First 5)

$payload = [pscustomobject]@{
    generated_at = $generatedAt.ToString("s")
    route = [pscustomobject]@{
        status = $route
        reason = $reason
        session_tag = $sessionTag
        model = $model
        prefer_local = $preferLocal
        status_age_minutes = $statusAgeMinutes
    }
    guards = [pscustomobject]@{
        rg_governor = $rgRunning
        rg_governor_pid = $rgPid
        lm_memory_guard = $lmRunning
        lm_memory_guard_pid = $lmPid
        adaptive_watch = $watchRunning
        adaptive_watch_pid = $watchPid
        adaptive_watch_guard = $watchGuardRunning
        adaptive_watch_guard_pid = $watchGuardPid
    }
    metrics = [pscustomobject]@{
        cpu_percent = $cpu
        memory_percent = $mem
        gpu_percent = $gpu
        gpu_memory_percent = $gpuMem
        ide_cpu_percent = $ideCpu
        gpu_offload_intent = $gpuOffloadIntent
        focus_window_active = $focusWindowActive
    }
    watch = [pscustomobject]@{
        adaptive_polling = $watchAdaptivePolling
        poll_default_seconds = $watchPollDefault
        poll_min_seconds = $watchPollMin
        poll_max_seconds = $watchPollMax
        next_poll_seconds = $watchNextPoll
        auto_tune_active = $watchTuneActive
        auto_tune_samples = $watchTuneSamples
        auto_tune_min_samples = $watchTuneMin
        auto_tune_warming = $watchTuneWarming
        auto_tune_warm_remaining_samples = $watchTuneWarmRemaining
        pressure_cpu_pct = $watchPressureCpu
        pressure_memory_pct = $watchPressureMem
        pressure_gpu_offload_intent = $watchPressureIntent
        pressure_cpu_pct_base = $watchPressureCpuBase
        pressure_memory_pct_base = $watchPressureMemBase
        pressure_gpu_offload_intent_base = $watchPressureIntentBase
    }
    repo_scope = [pscustomobject]@{
        status = $repoScopeStatus
        ok = $repoScopeOk
        repo_count = $repoScopeRepoCount
        max_repos = $repoScopeMaxRepos
        allow_any = $repoScopeAllowAny
        warnings = $repoScopeWarnings
        errors = $repoScopeErrors
        report_path = $repoScopeReportFile
    }
    lmstudio_load_failure_cache = [pscustomobject]@{
        path = $failureCacheFile
        entries = $failureEntries.Count
        top_entries = $failureTop
    }
}

if ($Json) {
    $payload | ConvertTo-Json -Depth 8
    exit 0
}

$summary = "AAS_RUNTIME route=$route reason=$reason session=$sessionTag model=$model prefer_local=$preferLocal scope=$repoScopeStatus guards=rg:$rgRunning,lm:$lmRunning,watch:$watchRunning,guard:$watchGuardRunning poll=${watchNextPoll}s tune=${watchTuneActive}(${watchTuneSamples}/${watchTuneMin}) warm=$watchTuneWarming remain=$watchTuneWarmRemaining cpu=$cpu mem=$mem gpu=$gpu/$gpuMem ide=$ideCpu intent=$gpuOffloadIntent focus=$focusWindowActive fail_cache=$($failureEntries.Count)"

if ($Quiet) {
    Write-Output $summary
    exit 0
}

Write-Host $summary -ForegroundColor Cyan
if ($failureTop.Count -gt 0) {
    Write-Host "Top failure-cache entries:" -ForegroundColor Gray
    foreach ($row in $failureTop) {
        Write-Host ("- {0} :: {1} (failures={2})" -f $row.model, $row.target, $row.failures) -ForegroundColor Gray
    }
}
