param(
    [switch]$Start,
    [switch]$Stop,
    [switch]$Status,
    [switch]$RotateLogs,
    [switch]$ForceRotate,
    [switch]$GuardLoop,
    [int]$GuardPollSeconds = 30,
    [bool]$AutoHeal = $true,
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
    [int]$MaxLogMB = 25,
    [int]$MaxLogBackups = 4,
    [int]$MaxLogBackupAgeDays = 7,
    [int]$MinSwitchMinutes = 20,
    [int]$Top = 8,
    [int]$WatchSeconds = 0,
    [string]$FallbackModel = "gpt-4o-mini",
    [switch]$Persist,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$managerScriptPath = $MyInvocation.MyCommand.Path
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$watchScript = Join-Path $scriptDir "agentic_auto_profile_watch.ps1"
$pidFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.pid"
$guardPidFile = Join-Path $projectRoot "artifacts\agentic_auto_watch_guard.pid"
$startConfigFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.start.json"
$stateFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.state.json"
$rotatePendingFile = Join-Path $projectRoot "artifacts\agentic_auto_watch.rotate_pending"
$stdoutLog = Join-Path $projectRoot "artifacts\agentic_auto_watch.out.log"
$stderrLog = Join-Path $projectRoot "artifacts\agentic_auto_watch.err.log"
$guardOutLog = Join-Path $projectRoot "artifacts\agentic_auto_watch_guard.out.log"
$guardErrLog = Join-Path $projectRoot "artifacts\agentic_auto_watch_guard.err.log"

if (-not (Test-Path $watchScript)) {
    throw "Missing script: $watchScript"
}
if ($AutoTuneHistoryRetainSamples -lt $AutoTuneWindowSamples) {
    throw "AutoTuneHistoryRetainSamples must be >= AutoTuneWindowSamples"
}
if ($AutoTuneWarmupPollSeconds -lt $MinPollSeconds -or $AutoTuneWarmupPollSeconds -gt $MaxPollSeconds) {
    throw "AutoTuneWarmupPollSeconds must be within [MinPollSeconds, MaxPollSeconds]"
}
if ($MaxLogMB -lt 1) {
    throw "MaxLogMB must be at least 1"
}
if ($MaxLogBackups -lt 0) {
    throw "MaxLogBackups must be >= 0"
}
if ($MaxLogBackupAgeDays -lt 1) {
    throw "MaxLogBackupAgeDays must be at least 1"
}
if ($GuardPollSeconds -lt 10) {
    throw "GuardPollSeconds must be at least 10"
}

function Get-LogSizeMB {
    param([string]$Path)

    if (-not (Test-Path $Path)) {
        return 0.0
    }

    try {
        $item = Get-Item $Path -ErrorAction Stop
        return [math]::Round(($item.Length / 1MB), 2)
    } catch {
        return 0.0
    }
}

function Rotate-LogFile {
    param(
        [string]$Path,
        [int]$MaxMb,
        [int]$MaxBackups,
        [switch]$Force
    )

    if (-not (Test-Path $Path)) {
        return $false
    }

    $sizeMb = Get-LogSizeMB -Path $Path
    if (-not $Force -and $sizeMb -lt $MaxMb) {
        return $false
    }

    function Move-WithRetry {
        param(
            [string]$From,
            [string]$To,
            [int]$Attempts = 24,
            [int]$SleepMs = 250
        )

        for ($a = 0; $a -lt $Attempts; $a++) {
            try {
                Move-Item $From $To -Force -ErrorAction Stop
                return $true
            } catch {
                Start-Sleep -Milliseconds $SleepMs
            }
        }
        return $false
    }

    function CopyAndTruncate-WithRetry {
        param(
            [string]$From,
            [string]$To,
            [int]$Attempts = 24,
            [int]$SleepMs = 250
        )

        for ($a = 0; $a -lt $Attempts; $a++) {
            try {
                Copy-Item $From $To -Force -ErrorAction Stop
                Clear-Content -Path $From -Force -ErrorAction Stop
                return $true
            } catch {
                Start-Sleep -Milliseconds $SleepMs
            }
        }

        return $false
    }

    if ($MaxBackups -eq 0) {
        try {
            Remove-Item $Path -Force -ErrorAction Stop
            return $true
        } catch {
            return $false
        }
    }

    $oldest = "$Path.$MaxBackups"
    if (Test-Path $oldest) {
        try {
            Remove-Item $oldest -Force -ErrorAction Stop
        } catch {
            return $false
        }
    }

    for ($i = $MaxBackups - 1; $i -ge 1; $i--) {
        $src = "$Path.$i"
        $dst = "$Path." + ($i + 1)
        if (Test-Path $src) {
            $okShift = Move-WithRetry -From $src -To $dst
            if (-not $okShift) {
                return $false
            }
        }
    }

    $ok = Move-WithRetry -From $Path -To "$Path.1"
    if ($ok) {
        return $true
    }

    # Fallback for cases where rename is blocked but read/write sharing is allowed.
    $okFallback = CopyAndTruncate-WithRetry -From $Path -To "$Path.1"
    return $okFallback
}

function Prune-OldLogBackups {
    param(
        [string]$Path,
        [int]$MaxAgeDays
    )

    $dir = Split-Path -Parent $Path
    $leaf = Split-Path -Leaf $Path
    if (-not $dir -or -not (Test-Path $dir)) {
        return 0
    }

    $cutoff = (Get-Date).AddDays(-$MaxAgeDays)
    $removed = 0

    $items = Get-ChildItem -Path $dir -Filter "$leaf.*" -File -ErrorAction SilentlyContinue
    foreach ($item in $items) {
        if ($item.Name -notmatch '\.\d+$') {
            continue
        }
        if ($item.LastWriteTime -lt $cutoff) {
            try {
                Remove-Item $item.FullName -Force -ErrorAction Stop
                $removed++
            } catch {
            }
        }
    }

    return $removed
}

function Get-WatchProcess {
    if (-not (Test-Path $pidFile)) {
        return $null
    }

    $watchPid = Get-Content $pidFile -ErrorAction SilentlyContinue
    if (-not $watchPid) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
        return $null
    }

    $proc = Get-Process -Id $watchPid -ErrorAction SilentlyContinue
    if (-not $proc) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
        return $null
    }

    return $proc
}

function Get-GuardProcess {
    if (-not (Test-Path $guardPidFile)) {
        return $null
    }

    $guardPid = Get-Content $guardPidFile -ErrorAction SilentlyContinue
    if (-not $guardPid) {
        Remove-Item $guardPidFile -ErrorAction SilentlyContinue
        return $null
    }

    $proc = Get-Process -Id $guardPid -ErrorAction SilentlyContinue
    if (-not $proc) {
        Remove-Item $guardPidFile -ErrorAction SilentlyContinue
        return $null
    }

    return $proc
}

function Save-StartConfig {
    $payload = [pscustomobject]@{
        poll_seconds = $PollSeconds
        adaptive_polling = $AdaptivePolling
        min_poll_seconds = $MinPollSeconds
        max_poll_seconds = $MaxPollSeconds
        pressure_cpu_pct = $PressureCpuPct
        pressure_memory_pct = $PressureMemoryPct
        pressure_gpu_offload_intent = $PressureGpuOffloadIntent
        auto_tune_pressure_thresholds = $AutoTunePressureThresholds
        auto_tune_window_samples = $AutoTuneWindowSamples
        auto_tune_min_samples = $AutoTuneMinSamples
        auto_tune_history_retain_samples = $AutoTuneHistoryRetainSamples
        auto_tune_warmup_poll_seconds = $AutoTuneWarmupPollSeconds
        auto_tune_cpu_slack_pct = $AutoTuneCpuSlackPct
        auto_tune_memory_slack_pct = $AutoTuneMemorySlackPct
        auto_tune_intent_slack_pct = $AutoTuneIntentSlackPct
        auto_tune_cpu_min_pct = $AutoTuneCpuMinPct
        auto_tune_cpu_max_pct = $AutoTuneCpuMaxPct
        auto_tune_memory_min_pct = $AutoTuneMemoryMinPct
        auto_tune_memory_max_pct = $AutoTuneMemoryMaxPct
        auto_tune_intent_min_pct = $AutoTuneIntentMinPct
        auto_tune_intent_max_pct = $AutoTuneIntentMaxPct
        max_log_mb = $MaxLogMB
        max_log_backups = $MaxLogBackups
        max_log_backup_age_days = $MaxLogBackupAgeDays
        min_switch_minutes = $MinSwitchMinutes
        top = $Top
        fallback_model = $FallbackModel
        watch_seconds = $WatchSeconds
        persist = [bool]$Persist
        guard_poll_seconds = $GuardPollSeconds
    }

    $json = $payload | ConvertTo-Json -Depth 6
    Set-Content -Path $startConfigFile -Value $json -Encoding utf8
}

function Build-StartArgumentsFromConfig {
    if (-not (Test-Path $startConfigFile)) {
        return $null
    }

    $cfg = $null
    try {
        $cfg = Get-Content $startConfigFile -Raw | ConvertFrom-Json
    } catch {
        return $null
    }

    if (-not $cfg) {
        return $null
    }

    $args = @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", "`"$managerScriptPath`"",
        "-Start",
        "-PollSeconds", "$(if ($cfg.poll_seconds) { $cfg.poll_seconds } else { 300 })",
        "-AdaptivePolling:$(if ($cfg.adaptive_polling -ne $null) { [bool]$cfg.adaptive_polling } else { $true })",
        "-MinPollSeconds", "$(if ($cfg.min_poll_seconds) { $cfg.min_poll_seconds } else { 90 })",
        "-MaxPollSeconds", "$(if ($cfg.max_poll_seconds) { $cfg.max_poll_seconds } else { 600 })",
        "-PressureCpuPct", "$(if ($cfg.pressure_cpu_pct) { $cfg.pressure_cpu_pct } else { 75 })",
        "-PressureMemoryPct", "$(if ($cfg.pressure_memory_pct) { $cfg.pressure_memory_pct } else { 80 })",
        "-PressureGpuOffloadIntent", "$(if ($cfg.pressure_gpu_offload_intent) { $cfg.pressure_gpu_offload_intent } else { 70 })",
        "-AutoTunePressureThresholds:$(if ($cfg.auto_tune_pressure_thresholds -ne $null) { [bool]$cfg.auto_tune_pressure_thresholds } else { $true })",
        "-AutoTuneWindowSamples", "$(if ($cfg.auto_tune_window_samples) { $cfg.auto_tune_window_samples } else { 24 })",
        "-AutoTuneMinSamples", "$(if ($cfg.auto_tune_min_samples) { $cfg.auto_tune_min_samples } else { 6 })",
        "-AutoTuneHistoryRetainSamples", "$(if ($cfg.auto_tune_history_retain_samples) { $cfg.auto_tune_history_retain_samples } else { 240 })",
        "-AutoTuneWarmupPollSeconds", "$(if ($cfg.auto_tune_warmup_poll_seconds) { $cfg.auto_tune_warmup_poll_seconds } else { 180 })",
        "-AutoTuneCpuSlackPct", "$(if ($cfg.auto_tune_cpu_slack_pct) { $cfg.auto_tune_cpu_slack_pct } else { 8 })",
        "-AutoTuneMemorySlackPct", "$(if ($cfg.auto_tune_memory_slack_pct) { $cfg.auto_tune_memory_slack_pct } else { 5 })",
        "-AutoTuneIntentSlackPct", "$(if ($cfg.auto_tune_intent_slack_pct) { $cfg.auto_tune_intent_slack_pct } else { 10 })",
        "-AutoTuneCpuMinPct", "$(if ($cfg.auto_tune_cpu_min_pct) { $cfg.auto_tune_cpu_min_pct } else { 65 })",
        "-AutoTuneCpuMaxPct", "$(if ($cfg.auto_tune_cpu_max_pct) { $cfg.auto_tune_cpu_max_pct } else { 95 })",
        "-AutoTuneMemoryMinPct", "$(if ($cfg.auto_tune_memory_min_pct) { $cfg.auto_tune_memory_min_pct } else { 72 })",
        "-AutoTuneMemoryMaxPct", "$(if ($cfg.auto_tune_memory_max_pct) { $cfg.auto_tune_memory_max_pct } else { 94 })",
        "-AutoTuneIntentMinPct", "$(if ($cfg.auto_tune_intent_min_pct) { $cfg.auto_tune_intent_min_pct } else { 50 })",
        "-AutoTuneIntentMaxPct", "$(if ($cfg.auto_tune_intent_max_pct) { $cfg.auto_tune_intent_max_pct } else { 95 })",
        "-MaxLogMB", "$(if ($cfg.max_log_mb) { $cfg.max_log_mb } else { 25 })",
        "-MaxLogBackups", "$(if ($cfg.max_log_backups -ne $null) { $cfg.max_log_backups } else { 4 })",
        "-MaxLogBackupAgeDays", "$(if ($cfg.max_log_backup_age_days) { $cfg.max_log_backup_age_days } else { 7 })",
        "-MinSwitchMinutes", "$(if ($cfg.min_switch_minutes) { $cfg.min_switch_minutes } else { 20 })",
        "-Top", "$(if ($cfg.top) { $cfg.top } else { 8 })",
        "-FallbackModel", "`"$(if ($cfg.fallback_model) { $cfg.fallback_model } else { 'gpt-4o-mini' })`"",
        "-AutoHeal:$false"
    )

    if ($cfg.watch_seconds -and [int]$cfg.watch_seconds -gt 0) {
        $args += @("-WatchSeconds", "$($cfg.watch_seconds)")
    }
    if ($cfg.persist -eq $true) {
        $args += "-Persist"
    }

    return $args
}

if ($GuardLoop) {
    if ($DryRun) {
        Write-Host "Dry-run: would run auto-heal guard loop" -ForegroundColor DarkGray
        exit 0
    }

    $PID | Out-File $guardPidFile
    Write-Host "agentic auto-watch guard loop started (PID: $PID, poll=${GuardPollSeconds}s)" -ForegroundColor Gray

    $pwshCmd = Get-Command pwsh -ErrorAction SilentlyContinue
    $hostExe = if ($pwshCmd) { $pwshCmd.Source } else { "powershell" }

    while ($true) {
        $watch = Get-WatchProcess
        if (-not $watch) {
            $startArgs = Build-StartArgumentsFromConfig
            if (-not $startArgs) {
                $startArgs = @(
                    "-NoProfile",
                    "-ExecutionPolicy", "Bypass",
                    "-File", "`"$managerScriptPath`"",
                    "-Start",
                    "-AutoHeal:$false"
                )
            }

            try {
                Start-Process -FilePath $hostExe -ArgumentList $startArgs -WindowStyle Hidden | Out-Null
                Write-Host "agentic auto-watch guard restarted watch process" -ForegroundColor Gray
            } catch {
                Write-Host "agentic auto-watch guard failed to restart watch: $($_.Exception.Message)" -ForegroundColor Yellow
            }
        }

        Start-Sleep -Seconds $GuardPollSeconds
    }
}

if ($Status) {
    $proc = Get-WatchProcess
    $guard = Get-GuardProcess
    if ($proc) {
        Write-Host "agentic auto-watch: running (PID: $($proc.Id))" -ForegroundColor Green
        Write-Host "auto-heal guard: $(if ($guard) { "running (PID: $($guard.Id))" } else { "not running" })" -ForegroundColor Gray
        Write-Host "stdout: $stdoutLog" -ForegroundColor Gray
        Write-Host "stderr: $stderrLog" -ForegroundColor Gray
        Write-Host "guard stdout: $guardOutLog" -ForegroundColor Gray
        Write-Host "guard stderr: $guardErrLog" -ForegroundColor Gray
        Write-Host "log policy: rotate at ${MaxLogMB}MB, keep ${MaxLogBackups} backup(s), prune older than ${MaxLogBackupAgeDays} day(s)" -ForegroundColor Gray
        if (Test-Path $rotatePendingFile) {
            Write-Host "log rotate pending: true" -ForegroundColor Yellow
        }
        $stdoutMb = Get-LogSizeMB -Path $stdoutLog
        $stderrMb = Get-LogSizeMB -Path $stderrLog
        Write-Host "log size: stdout=${stdoutMb}MB stderr=${stderrMb}MB" -ForegroundColor Gray
        if (Test-Path $stateFile) {
            Write-Host "state:  $stateFile" -ForegroundColor Gray
            try {
                $state = Get-Content $stateFile -Raw | ConvertFrom-Json
                if ($state) {
                    Write-Host "next poll: $($state.poll_next_seconds)s" -ForegroundColor Gray
                    Write-Host "pressure thresholds: CPU $($state.pressure_cpu_pct)% MEM $($state.pressure_memory_pct)% INTENT $($state.pressure_gpu_offload_intent)%" -ForegroundColor Gray
                    if ($null -ne $state.auto_tune_active) {
                        Write-Host "auto-tune: $($state.auto_tune_active) (samples: $($state.auto_tune_history_samples))" -ForegroundColor Gray
                    }
                    if ($null -ne $state.auto_tune_warming) {
                        Write-Host "auto-tune warming: $($state.auto_tune_warming) (target: $($state.auto_tune_min_samples), warmup poll: $($state.auto_tune_warmup_poll_seconds)s)" -ForegroundColor Gray
                        if ([bool]$state.auto_tune_warming -and $state.auto_tune_history_samples -ne $null -and $state.auto_tune_min_samples -ne $null) {
                            $remaining = [math]::Max(0, [int]$state.auto_tune_min_samples - [int]$state.auto_tune_history_samples)
                            $etaSeconds = $remaining * [int]$state.auto_tune_warmup_poll_seconds
                            $etaMinutes = [math]::Round(($etaSeconds / 60.0), 2)
                            Write-Host "warm-up remaining: $remaining sample(s) (~${etaMinutes}m)" -ForegroundColor Gray
                        }
                    }
                }
            } catch {
            }
        }
    } else {
        Write-Host "agentic auto-watch: not running" -ForegroundColor Yellow
        Write-Host "auto-heal guard: $(if ($guard) { "running (PID: $($guard.Id))" } else { "not running" })" -ForegroundColor Gray
        Write-Host "guard stdout: $guardOutLog" -ForegroundColor Gray
        Write-Host "guard stderr: $guardErrLog" -ForegroundColor Gray
    }
    exit 0
}

if ($RotateLogs) {
    $proc = Get-WatchProcess
    if ($proc) {
        Write-Host "Cannot rotate logs while watch is running (PID: $($proc.Id)). Stop it first." -ForegroundColor Yellow
        exit 1
    }

    if ($DryRun) {
        Write-Host "Dry-run: would rotate logs using policy max=${MaxLogMB}MB backups=${MaxLogBackups} maxAgeDays=${MaxLogBackupAgeDays} force=${ForceRotate}" -ForegroundColor DarkGray
        exit 0
    }

    $outExists = Test-Path $stdoutLog
    $errExists = Test-Path $stderrLog
    $rotatedOut = Rotate-LogFile -Path $stdoutLog -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups -Force:$ForceRotate
    $rotatedErr = Rotate-LogFile -Path $stderrLog -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups -Force:$ForceRotate
    $prunedOut = Prune-OldLogBackups -Path $stdoutLog -MaxAgeDays $MaxLogBackupAgeDays
    $prunedErr = Prune-OldLogBackups -Path $stderrLog -MaxAgeDays $MaxLogBackupAgeDays
    $prunedTotal = $prunedOut + $prunedErr
    if ($rotatedOut -or $rotatedErr) {
        Write-Host "Rotated watch logs." -ForegroundColor Green
        if ($prunedTotal -gt 0) {
            Write-Host "Pruned $prunedTotal old watch backup log(s)." -ForegroundColor Gray
        }
    } elseif ($outExists -or $errExists) {
        Write-Host "Watch logs exist but could not be rotated (file may still be in use)." -ForegroundColor Yellow
        Set-Content -Path $rotatePendingFile -Value (Get-Date -Format s) -Encoding ascii
        Write-Host "Marked rotation as pending; it will retry on next start." -ForegroundColor Yellow
        if ($prunedTotal -gt 0) {
            Write-Host "Pruned $prunedTotal old watch backup log(s)." -ForegroundColor Gray
        }
    } else {
        Write-Host "No watch logs needed rotation." -ForegroundColor Gray
        if ($prunedTotal -gt 0) {
            Write-Host "Pruned $prunedTotal old watch backup log(s)." -ForegroundColor Gray
        }
    }
    exit 0
}

if ($Stop) {
    $guard = Get-GuardProcess
    if ($guard) {
        Write-Host "Stopping auto-heal guard (PID: $($guard.Id))..." -ForegroundColor Yellow
        if (-not $DryRun) {
            Stop-Process -Id $guard.Id -Force -ErrorAction SilentlyContinue
        }
    }

    $proc = Get-WatchProcess
    if ($proc) {
        Write-Host "Stopping agentic auto-watch (PID: $($proc.Id))..." -ForegroundColor Yellow
        if (-not $DryRun) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        }
    } else {
        Write-Host "agentic auto-watch is not running." -ForegroundColor Gray
    }

    if (-not $DryRun) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
        Remove-Item $guardPidFile -ErrorAction SilentlyContinue
    }
    exit 0
}

if (-not $Start) {
    Write-Host "No action specified. Use -Start, -Stop, -Status, or -RotateLogs." -ForegroundColor Yellow
    exit 1
}

$existing = Get-WatchProcess
if ($existing) {
    Write-Host "agentic auto-watch already running (PID: $($existing.Id))" -ForegroundColor Gray
    exit 0
}

if (Test-Path $pidFile) {
    Remove-Item $pidFile -ErrorAction SilentlyContinue
}

if (-not $DryRun) {
    Save-StartConfig

    $retryPendingRotate = Test-Path $rotatePendingFile
    $rotatedOut = Rotate-LogFile -Path $stdoutLog -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups -Force:$retryPendingRotate
    $rotatedErr = Rotate-LogFile -Path $stderrLog -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups -Force:$retryPendingRotate
    $prunedOut = Prune-OldLogBackups -Path $stdoutLog -MaxAgeDays $MaxLogBackupAgeDays
    $prunedErr = Prune-OldLogBackups -Path $stderrLog -MaxAgeDays $MaxLogBackupAgeDays
    if ($rotatedOut -or $rotatedErr) {
        Write-Host "Rotated watch logs before start (>${MaxLogMB}MB policy)." -ForegroundColor Gray
        if ($retryPendingRotate -and (Test-Path $rotatePendingFile)) {
            Remove-Item $rotatePendingFile -Force -ErrorAction SilentlyContinue
        }
    }
    $prunedTotal = $prunedOut + $prunedErr
    if ($prunedTotal -gt 0) {
        Write-Host "Pruned $prunedTotal old watch backup log(s) before start." -ForegroundColor Gray
    }
}

$pwshCmd = Get-Command pwsh -ErrorAction SilentlyContinue
$hostExe = if ($pwshCmd) { $pwshCmd.Source } else { "powershell" }

$args = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$watchScript`"",
    "-PollSeconds", "$PollSeconds",
    "-AdaptivePolling:$AdaptivePolling",
    "-MinPollSeconds", "$MinPollSeconds",
    "-MaxPollSeconds", "$MaxPollSeconds",
    "-PressureCpuPct", "$PressureCpuPct",
    "-PressureMemoryPct", "$PressureMemoryPct",
    "-PressureGpuOffloadIntent", "$PressureGpuOffloadIntent",
    "-AutoTunePressureThresholds:$AutoTunePressureThresholds",
    "-AutoTuneWindowSamples", "$AutoTuneWindowSamples",
    "-AutoTuneMinSamples", "$AutoTuneMinSamples",
    "-AutoTuneHistoryRetainSamples", "$AutoTuneHistoryRetainSamples",
    "-AutoTuneWarmupPollSeconds", "$AutoTuneWarmupPollSeconds",
    "-AutoTuneCpuSlackPct", "$AutoTuneCpuSlackPct",
    "-AutoTuneMemorySlackPct", "$AutoTuneMemorySlackPct",
    "-AutoTuneIntentSlackPct", "$AutoTuneIntentSlackPct",
    "-AutoTuneCpuMinPct", "$AutoTuneCpuMinPct",
    "-AutoTuneCpuMaxPct", "$AutoTuneCpuMaxPct",
    "-AutoTuneMemoryMinPct", "$AutoTuneMemoryMinPct",
    "-AutoTuneMemoryMaxPct", "$AutoTuneMemoryMaxPct",
    "-AutoTuneIntentMinPct", "$AutoTuneIntentMinPct",
    "-AutoTuneIntentMaxPct", "$AutoTuneIntentMaxPct",
    "-MinSwitchMinutes", "$MinSwitchMinutes",
    "-Top", "$Top",
    "-FallbackModel", "`"$FallbackModel`""
)
if ($WatchSeconds -gt 0) {
    $args += @("-WatchSeconds", "$WatchSeconds")
}
if ($Persist) {
    $args += "-Persist"
}
if ($DryRun) {
    Write-Host "Dry-run: would start agentic auto-watch" -ForegroundColor DarkGray
    Write-Host "$hostExe $($args -join ' ')" -ForegroundColor Gray
    exit 0
}

$proc = Start-Process -FilePath $hostExe -ArgumentList $args -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog
$proc.Id | Out-File $pidFile
Write-Host "agentic auto-watch started (PID: $($proc.Id))" -ForegroundColor Green
Write-Host "stdout: $stdoutLog" -ForegroundColor Gray
Write-Host "stderr: $stderrLog" -ForegroundColor Gray

if (-not $DryRun -and $AutoHeal) {
    $guardExisting = Get-GuardProcess
    if (-not $guardExisting) {
        $guardArgs = @(
            "-NoProfile",
            "-ExecutionPolicy", "Bypass",
            "-File", "`"$managerScriptPath`"",
            "-GuardLoop",
            "-GuardPollSeconds", "$GuardPollSeconds"
        )
        $guardProc = Start-Process -FilePath $hostExe -ArgumentList $guardArgs -WindowStyle Hidden -PassThru -RedirectStandardOutput $guardOutLog -RedirectStandardError $guardErrLog
        $guardProc.Id | Out-File $guardPidFile
        Write-Host "auto-heal guard started (PID: $($guardProc.Id))" -ForegroundColor Gray
    } else {
        Write-Host "auto-heal guard already running (PID: $($guardExisting.Id))" -ForegroundColor Gray
    }
}
