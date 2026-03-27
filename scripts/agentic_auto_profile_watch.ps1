param(
    [int]$PollSeconds = 300,
    [bool]$AdaptivePolling = $true,
    [int]$MinPollSeconds = 90,
    [int]$MaxPollSeconds = 600,
    [double]$PressureCpuPct = 75,
    [double]$PressureMemoryPct = 80,
    [double]$PressureGpuOffloadIntent = 70,
    [bool]$AutoTunePressureThresholds = $true,
    [int]$AutoTuneWindowSamples = 24,
    [int]$AutoTuneMinSamples = 6,
    [int]$AutoTuneHistoryRetainSamples = 240,
    [int]$AutoTuneWarmupPollSeconds = 180,
    [double]$AutoTuneCpuSlackPct = 8,
    [double]$AutoTuneMemorySlackPct = 5,
    [double]$AutoTuneIntentSlackPct = 10,
    [double]$AutoTuneCpuMinPct = 65,
    [double]$AutoTuneCpuMaxPct = 95,
    [double]$AutoTuneMemoryMinPct = 72,
    [double]$AutoTuneMemoryMaxPct = 94,
    [double]$AutoTuneIntentMinPct = 50,
    [double]$AutoTuneIntentMaxPct = 95,
    [int]$MinSwitchMinutes = 20,
    [int]$Top = 8,
    [int]$WatchSeconds = 0,
    [string]$FallbackModel = "gpt-4o-mini",
    [switch]$Persist,
    [switch]$DryRun,
    [string]$LogPath
)

$ErrorActionPreference = "Stop"

if ($PollSeconds -lt 15) {
    throw "PollSeconds must be at least 15"
}
if ($MinPollSeconds -lt 15) {
    throw "MinPollSeconds must be at least 15"
}
if ($MaxPollSeconds -lt $MinPollSeconds) {
    throw "MaxPollSeconds must be >= MinPollSeconds"
}
if ($AutoTuneWindowSamples -lt 3) {
    throw "AutoTuneWindowSamples must be at least 3"
}
if ($AutoTuneMinSamples -lt 3) {
    throw "AutoTuneMinSamples must be at least 3"
}
if ($AutoTuneMinSamples -gt $AutoTuneWindowSamples) {
    throw "AutoTuneMinSamples must be <= AutoTuneWindowSamples"
}
if ($AutoTuneHistoryRetainSamples -lt $AutoTuneWindowSamples) {
    throw "AutoTuneHistoryRetainSamples must be >= AutoTuneWindowSamples"
}
if ($AutoTuneWarmupPollSeconds -lt $MinPollSeconds -or $AutoTuneWarmupPollSeconds -gt $MaxPollSeconds) {
    throw "AutoTuneWarmupPollSeconds must be within [MinPollSeconds, MaxPollSeconds]"
}
if ($MinSwitchMinutes -lt 0) {
    throw "MinSwitchMinutes must be >= 0"
}
if ($Top -lt 3) {
    throw "Top must be at least 3"
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$autoScript = Join-Path $scriptDir "agentic_auto_profile.ps1"
$statusPath = Join-Path $projectRoot "artifacts\agentic_resource_status.json"
$envelopePath = Join-Path $projectRoot "artifacts\agent_session_envelope.json"
$watchStatePath = Join-Path $projectRoot "artifacts\agentic_auto_watch.state.json"
$watchHistoryPath = Join-Path $projectRoot "artifacts\agentic_auto_watch.history.jsonl"

if (-not (Test-Path $autoScript)) {
    throw "Missing script: $autoScript"
}

if (-not $LogPath) {
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $LogPath = Join-Path $projectRoot "artifacts\diagnostics\agentic_auto_watch_$stamp.log"
}

$logDir = Split-Path -Parent $LogPath
if ($logDir) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}

function Write-WatchLog {
    param([string]$Message)
    $line = "[{0}] {1}" -f (Get-Date -Format "s"), $Message
    Add-Content -Path $LogPath -Value $line
    Write-Host $line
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

function Clamp-Range {
    param(
        [double]$Value,
        [double]$Min,
        [double]$Max
    )

    if ($Value -lt $Min) {
        return $Min
    }
    if ($Value -gt $Max) {
        return $Max
    }
    return [math]::Round($Value, 2)
}

function Get-Percentile {
    param(
        [double[]]$Values,
        [double]$Percentile
    )

    if (-not $Values -or $Values.Count -eq 0) {
        return $null
    }

    $sorted = $Values | Sort-Object
    $rank = [math]::Floor((($Percentile / 100.0) * ($sorted.Count - 1)))
    return [double]$sorted[$rank]
}

function Get-PressureMetrics {
    $cpu = $null
    $mem = $null
    $gpuIntent = $null
    $focusWindowActive = $false

    if (Test-Path $statusPath) {
        try {
            $status = Get-Content $statusPath -Raw | ConvertFrom-Json
            $cpu = Parse-NullableDouble -Value $status.route_cpu
            $mem = Parse-NullableDouble -Value $status.route_memory
        } catch {
        }
    }

    if (Test-Path $envelopePath) {
        try {
            $envelope = Get-Content $envelopePath -Raw | ConvertFrom-Json
            if ($envelope.resource_mode) {
                $gpuIntent = Parse-NullableDouble -Value $envelope.resource_mode.gpu_offload_intent
                if ($null -ne $envelope.resource_mode.focus_window_active) {
                    $focusWindowActive = [bool]$envelope.resource_mode.focus_window_active
                }
            }
        } catch {
        }
    }

    return [pscustomobject]@{
        cpu_percent = $cpu
        memory_percent = $mem
        gpu_offload_intent = $gpuIntent
        focus_window_active = $focusWindowActive
    }
}

function Append-WatchHistorySample {
    param([pscustomobject]$Metrics)

    if (-not $Metrics) {
        return
    }

    $entry = [pscustomobject]@{
        timestamp = (Get-Date).ToString("s")
        cpu_percent = $Metrics.cpu_percent
        memory_percent = $Metrics.memory_percent
        gpu_offload_intent = $Metrics.gpu_offload_intent
        focus_window_active = [bool]$Metrics.focus_window_active
    }

    try {
        $line = $entry | ConvertTo-Json -Compress
        Add-Content -Path $watchHistoryPath -Value $line -Encoding utf8

        $lines = @(Get-Content $watchHistoryPath -ErrorAction Stop)
        if ($lines.Count -gt $AutoTuneHistoryRetainSamples) {
            $start = [math]::Max(0, $lines.Count - $AutoTuneHistoryRetainSamples)
            $tail = $lines[$start..($lines.Count - 1)]
            Set-Content -Path $watchHistoryPath -Value $tail -Encoding utf8
        }
    } catch {
    }
}

function Get-WatchHistorySamples {
    if (-not (Test-Path $watchHistoryPath)) {
        return @()
    }

    $result = New-Object System.Collections.Generic.List[object]
    $lines = @()
    try {
        $lines = Get-Content $watchHistoryPath -ErrorAction Stop
    } catch {
        return @()
    }

    if (-not $lines -or $lines.Count -eq 0) {
        return @()
    }

    $start = [math]::Max(0, $lines.Count - $AutoTuneWindowSamples)
    for ($i = $start; $i -lt $lines.Count; $i++) {
        $line = [string]$lines[$i]
        if (-not $line) {
            continue
        }
        try {
            $result.Add(($line | ConvertFrom-Json))
        } catch {
        }
    }

    if ($result.Count -eq 0) {
        return @()
    }

    return $result.ToArray()
}

function Get-TunedThresholds {
    param(
        [double]$CpuBase,
        [double]$MemoryBase,
        [double]$IntentBase,
        [object[]]$History
    )

    $cpuThreshold = $CpuBase
    $memoryThreshold = $MemoryBase
    $intentThreshold = $IntentBase
    $tuningActive = $false

    $sampleCount = if ($History) { $History.Count } else { 0 }
    if (-not $AutoTunePressureThresholds -or $sampleCount -lt $AutoTuneMinSamples) {
        return [pscustomobject]@{
            cpu_threshold = $cpuThreshold
            memory_threshold = $memoryThreshold
            intent_threshold = $intentThreshold
            tuning_active = $false
            sample_count = $sampleCount
        }
    }

    $cpuValues = @($History | ForEach-Object { Parse-NullableDouble -Value $_.cpu_percent } | Where-Object { $_ -ne $null })
    $memoryValues = @($History | ForEach-Object { Parse-NullableDouble -Value $_.memory_percent } | Where-Object { $_ -ne $null })
    $intentValues = @($History | ForEach-Object { Parse-NullableDouble -Value $_.gpu_offload_intent } | Where-Object { $_ -ne $null })

    if ($cpuValues.Count -ge $AutoTuneMinSamples) {
        $p75 = Get-Percentile -Values $cpuValues -Percentile 75
        if ($p75 -ne $null) {
            $candidate = ($p75 + $AutoTuneCpuSlackPct)
            $cpuThreshold = Clamp-Range -Value ((0.5 * $CpuBase) + (0.5 * $candidate)) -Min $AutoTuneCpuMinPct -Max $AutoTuneCpuMaxPct
            $tuningActive = $true
        }
    }

    if ($memoryValues.Count -ge $AutoTuneMinSamples) {
        $p75 = Get-Percentile -Values $memoryValues -Percentile 75
        if ($p75 -ne $null) {
            $candidate = ($p75 + $AutoTuneMemorySlackPct)
            $memoryThreshold = Clamp-Range -Value ((0.5 * $MemoryBase) + (0.5 * $candidate)) -Min $AutoTuneMemoryMinPct -Max $AutoTuneMemoryMaxPct
            $tuningActive = $true
        }
    }

    if ($intentValues.Count -ge $AutoTuneMinSamples) {
        $p75 = Get-Percentile -Values $intentValues -Percentile 75
        if ($p75 -ne $null) {
            $candidate = ($p75 + $AutoTuneIntentSlackPct)
            $intentThreshold = Clamp-Range -Value ((0.5 * $IntentBase) + (0.5 * $candidate)) -Min $AutoTuneIntentMinPct -Max $AutoTuneIntentMaxPct
            $tuningActive = $true
        }
    }

    return [pscustomobject]@{
        cpu_threshold = $cpuThreshold
        memory_threshold = $memoryThreshold
        intent_threshold = $intentThreshold
        tuning_active = $tuningActive
        sample_count = $sampleCount
    }
}

function Get-NextPollSeconds {
    if (-not $AdaptivePolling) {
        return $PollSeconds
    }

    $metrics = Get-PressureMetrics
    $cpu = $metrics.cpu_percent
    $mem = $metrics.memory_percent
    $gpuIntent = $metrics.gpu_offload_intent
    $focusWindowActive = [bool]$metrics.focus_window_active

    Append-WatchHistorySample -Metrics $metrics
    $history = Get-WatchHistorySamples
    $tuned = Get-TunedThresholds -CpuBase $PressureCpuPct -MemoryBase $PressureMemoryPct -IntentBase $PressureGpuOffloadIntent -History $history
    $effectivePressureCpuPct = [double]$tuned.cpu_threshold
    $effectivePressureMemoryPct = [double]$tuned.memory_threshold
    $effectivePressureGpuOffloadIntent = [double]$tuned.intent_threshold
    $isWarming = ([int]$tuned.sample_count -lt $AutoTuneMinSamples)

    $highPressure = (
        ($cpu -ne $null -and $cpu -ge $effectivePressureCpuPct) -or
        ($mem -ne $null -and $mem -ge $effectivePressureMemoryPct) -or
        ($gpuIntent -ne $null -and $gpuIntent -ge $effectivePressureGpuOffloadIntent)
    )

    $mediumPressure = (
        ($cpu -ne $null -and $cpu -ge ($effectivePressureCpuPct - 10)) -or
        ($mem -ne $null -and $mem -ge ($effectivePressureMemoryPct - 8)) -or
        $focusWindowActive
    )

    $candidate = $PollSeconds
    if ($highPressure) {
        $candidate = $MinPollSeconds
    } elseif ($mediumPressure) {
        $candidate = [int][math]::Round(($MinPollSeconds + $PollSeconds) / 2.0)
    } else {
        $candidate = $MaxPollSeconds
    }

    if ($candidate -lt $MinPollSeconds) {
        $candidate = $MinPollSeconds
    }
    if ($candidate -gt $MaxPollSeconds) {
        $candidate = $MaxPollSeconds
    }

    if ($AutoTunePressureThresholds -and $isWarming -and $candidate -gt $AutoTuneWarmupPollSeconds) {
        $candidate = $AutoTuneWarmupPollSeconds
    }

    $statePayload = [pscustomobject]@{
        timestamp = (Get-Date).ToString("s")
        adaptive_polling = $AdaptivePolling
        poll_default_seconds = $PollSeconds
        poll_next_seconds = $candidate
        poll_min_seconds = $MinPollSeconds
        poll_max_seconds = $MaxPollSeconds
        pressure_cpu_pct = [math]::Round($effectivePressureCpuPct, 2)
        pressure_memory_pct = [math]::Round($effectivePressureMemoryPct, 2)
        pressure_gpu_offload_intent = [math]::Round($effectivePressureGpuOffloadIntent, 2)
        pressure_cpu_pct_base = $PressureCpuPct
        pressure_memory_pct_base = $PressureMemoryPct
        pressure_gpu_offload_intent_base = $PressureGpuOffloadIntent
        auto_tune_pressure_thresholds = $AutoTunePressureThresholds
        auto_tune_window_samples = $AutoTuneWindowSamples
        auto_tune_min_samples = $AutoTuneMinSamples
        auto_tune_history_retain_samples = $AutoTuneHistoryRetainSamples
        auto_tune_warmup_poll_seconds = $AutoTuneWarmupPollSeconds
        auto_tune_active = [bool]$tuned.tuning_active
        auto_tune_history_samples = [int]$tuned.sample_count
        auto_tune_warming = $isWarming
        history_path = $watchHistoryPath
        metrics = [pscustomobject]@{
            cpu_percent = $cpu
            memory_percent = $mem
            gpu_offload_intent = $gpuIntent
            focus_window_active = $focusWindowActive
        }
    }

    try {
        $statePayload | ConvertTo-Json -Depth 6 | Set-Content -Path $watchStatePath -Encoding utf8
    } catch {
    }

    return $candidate
}

$until = if ($WatchSeconds -gt 0) { (Get-Date).AddSeconds($WatchSeconds) } else { $null }

Write-WatchLog "Auto profile watch started (poll=${PollSeconds}s adaptive=${AdaptivePolling} min=${MinPollSeconds}s max=${MaxPollSeconds}s autotune=${AutoTunePressureThresholds} cooldown=${MinSwitchMinutes}m top=$Top dryRun=$DryRun)"

while ($true) {
    if ($until -and (Get-Date) -ge $until) {
        break
    }

    try {
        $params = @{
            Top = $Top
            MinSwitchMinutes = $MinSwitchMinutes
            FallbackModel = $FallbackModel
        }
        if ($Persist) {
            $params["Persist"] = $true
        }
        if ($DryRun) {
            $params["DryRun"] = $true
        }

        Write-WatchLog "Running adaptive profile cycle"
        & $autoScript @params *> $null
        Write-WatchLog "Adaptive profile cycle completed"
    } catch {
        Write-WatchLog ("Adaptive profile cycle failed: " + $_.Exception.Message)
    }

    try {
        $nextPoll = Get-NextPollSeconds
    } catch {
        $nextPoll = $PollSeconds
        Write-WatchLog ("Adaptive polling fallback to ${PollSeconds}s: " + $_.Exception.Message)
    }
    Write-WatchLog "Next adaptive check in ${nextPoll}s"

    if ($until) {
        $remaining = [int][math]::Ceiling(($until - (Get-Date)).TotalSeconds)
        if ($remaining -le 0) {
            break
        }
        if ($nextPoll -gt $remaining) {
            $nextPoll = $remaining
        }
    }

    Start-Sleep -Seconds $nextPoll
}

Write-WatchLog "Auto profile watch stopped"
