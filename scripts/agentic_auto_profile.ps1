param(
    [int]$Top = 8,
    [double]$HighMemoryPct = 82,
    [double]$CriticalMemoryPct = 90,
    [double]$HighCpuPct = 85,
    [double]$CodingHighCpuPct = 80,
    [double]$InferenceHighCpuPct = 88,
    [double]$CloudFirstHighCpuPct = 84,
    [double]$HighAgentRamMB = 7000,
    [double]$HighCompressionMB = 4500,
    [double]$HighGpuUtilPct = 70,
    [double]$LowGpuUtilPct = 30,
    [bool]$PreferGpuOffload = $true,
    [double]$GpuOffloadIntentMin = 60,
    [bool]$EnableFocusMode = $true,
    [double]$FocusIdeCpuPct = 12,
    [bool]$BypassCooldownOnPressure = $true,
    [bool]$BypassCooldownOnRecovery = $true,
    [double]$CooldownBypassCpuDeltaPct = 5,
    [double]$RecoveryMemoryPct = 78,
    [double]$RecoveryCompressionMB = 5200,
    [int]$MinSwitchMinutes = 20,
    [switch]$ForceSwitch,
    [string]$FallbackModel = "gpt-4o-mini",
    [switch]$Persist,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$snapshotScript = Join-Path $scriptDir "agentic_resource_snapshot.ps1"
$sessionScript = Join-Path $scriptDir "agentic_session_profile.ps1"
$statusFile = Join-Path $projectRoot "artifacts\agentic_resource_status.json"

if (-not (Test-Path $snapshotScript)) {
    throw "Missing script: $snapshotScript"
}
if (-not (Test-Path $sessionScript)) {
    throw "Missing script: $sessionScript"
}

$tempSnapshot = Join-Path $env:TEMP ("aas_agentic_auto_profile_{0}.json" -f ([guid]::NewGuid().ToString("N")))

try {
    & $snapshotScript -Top $Top -OutputPath $tempSnapshot -Quiet | Out-Null
    $snapshot = Get-Content -LiteralPath $tempSnapshot -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
} finally {
    Remove-Item -LiteralPath $tempSnapshot -ErrorAction SilentlyContinue
}

$cpuPct = [double]$snapshot.system.cpu_percent
$memPct = [double]$snapshot.system.memory_percent
$gpuUtil = 0.0
if ($snapshot.gpus -and $snapshot.gpus.Count -gt 0) {
    $gpuUtil = [double](($snapshot.gpus | Measure-Object -Property util_percent -Average).Average)
}

$ideCpuPct = 0.0
if ($snapshot.developer_activity -and $snapshot.developer_activity.ide_cpu_percent -ne $null) {
    $ideCpuPct = [double]$snapshot.developer_activity.ide_cpu_percent
}

function Clamp-Percent {
    param([double]$Value)
    if ($Value -lt 0) {
        return 0.0
    }
    if ($Value -gt 100) {
        return 100.0
    }
    return [math]::Round($Value, 2)
}

$agentProc = $snapshot.top_memory_processes |
    Where-Object { $_.ProcessName -match "opencode-cli|Code|Kiro" } |
    Sort-Object WorkingSetMB -Descending |
    Select-Object -First 1
$compressionProc = $snapshot.top_memory_processes | Where-Object { $_.ProcessName -eq "Memory Compression" } | Select-Object -First 1

$agentRam = if ($agentProc) { [double]$agentProc.WorkingSetMB } else { 0.0 }
$compressionMb = if ($compressionProc) { [double]$compressionProc.WorkingSetMB } else { 0.0 }

$last = $null
if (Test-Path $statusFile) {
    try {
        $last = Get-Content $statusFile -Raw | ConvertFrom-Json
    } catch {
    }
}

$lastTag = if ($last -and $last.session_tag) { [string]$last.session_tag } else { "coding" }
$effectiveHighCpuPct = $HighCpuPct
switch ($lastTag) {
    "coding" { $effectiveHighCpuPct = $CodingHighCpuPct }
    "heavy-local-inference" { $effectiveHighCpuPct = $InferenceHighCpuPct }
    "cloud-first" { $effectiveHighCpuPct = $CloudFirstHighCpuPct }
}

$selected = "coding"
$reason = "default coding profile"

$cpuIntent = Clamp-Percent -Value ((($cpuPct - ($effectiveHighCpuPct - 10)) / 20.0) * 100.0)
$gpuIdleIntent = Clamp-Percent -Value (((($LowGpuUtilPct + 20) - $gpuUtil) / ($LowGpuUtilPct + 20)) * 100.0)
$memHeadroomIntent = Clamp-Percent -Value ((($CriticalMemoryPct - $memPct) / $CriticalMemoryPct) * 100.0)
$gpuOffloadIntent = [math]::Round((($cpuIntent * 0.45) + ($gpuIdleIntent * 0.35) + ($memHeadroomIntent * 0.20)), 2)
$focusWindowActive = ($EnableFocusMode -and $ideCpuPct -ge $FocusIdeCpuPct)
$criticalRamPressure = (
    $memPct -ge $CriticalMemoryPct -or
    (($agentRam -ge $HighAgentRamMB -or $compressionMb -ge $HighCompressionMB) -and $memPct -ge ($HighMemoryPct - 4))
)

if ($criticalRamPressure) {
    $selected = "cloud-first"
    $reason = "critical RAM pressure"
} elseif (
    $PreferGpuOffload -and
    $gpuOffloadIntent -ge $GpuOffloadIntentMin -and
    $memPct -lt $CriticalMemoryPct
) {
    $selected = "heavy-local-inference"
    $reason = "high GPU-offload intent ($gpuOffloadIntent)"
} elseif ($memPct -ge $HighMemoryPct -and -not $PreferGpuOffload) {
    $selected = "cloud-first"
    $reason = "high RAM pressure"
} elseif ($gpuUtil -ge $HighGpuUtilPct -and $memPct -lt $HighMemoryPct) {
    $selected = "heavy-local-inference"
    $reason = "GPU heavily used with manageable memory"
} elseif ($gpuUtil -le $LowGpuUtilPct) {
    $selected = "coding"
    $reason = "GPU mostly idle; favor efficient coding profile"
}

if ($focusWindowActive -and $selected -eq "heavy-local-inference" -and $gpuUtil -lt $HighGpuUtilPct) {
    $selected = "coding"
    $reason = "focus window active; prioritize interactive coding responsiveness"
}

$appliedProfile = $selected
$decisionNote = $reason

if (-not $ForceSwitch -and (Test-Path $statusFile)) {
    try {
        $lastTag = [string]$last.session_tag
        $lastApply = $null
        if ($last.timestamp) {
            $parsed = [datetime]::MinValue
            if ([datetime]::TryParse([string]$last.timestamp, [ref]$parsed)) {
                $lastApply = $parsed
            }
        }

        if ($lastTag -and $lastApply) {
            $ageMinutes = [math]::Round(((Get-Date) - $lastApply).TotalMinutes, 2)
            if ($lastTag -ne $selected -and $ageMinutes -lt $MinSwitchMinutes) {
                $allowBypass = $false
                if ($BypassCooldownOnPressure) {
                    $criticalPressure = (
                        $criticalRamPressure
                    )
                    $cpuPressureGpuIdle = (
                        $PreferGpuOffload -and
                        $gpuOffloadIntent -ge ($GpuOffloadIntentMin + $CooldownBypassCpuDeltaPct) -and
                        $memPct -lt $CriticalMemoryPct
                    )

                    $allowBypass = $criticalPressure -or $cpuPressureGpuIdle
                }

                if (-not $allowBypass -and $BypassCooldownOnRecovery) {
                    $recoveryReady = (
                        $lastTag -eq "cloud-first" -and
                        $selected -ne "cloud-first" -and
                        $memPct -lt $RecoveryMemoryPct -and
                        $compressionMb -lt $RecoveryCompressionMB -and
                        $agentRam -lt $HighAgentRamMB
                    )
                    if ($recoveryReady) {
                        $allowBypass = $true
                        $decisionNote = "cooldown bypassed for cloud-first recovery"
                    }
                }

                if ($allowBypass) {
                    if (-not $decisionNote -or $decisionNote -eq $reason) {
                        $decisionNote = "cooldown bypassed due to active pressure"
                    }
                } else {
                    $appliedProfile = $lastTag
                    $decisionNote = "held at $lastTag due to cooldown (${ageMinutes}m < ${MinSwitchMinutes}m)"
                }
            }
        }
    } catch {
    }
}

Write-Host "Auto profile decision: $selected ($reason)" -ForegroundColor Cyan
if ($appliedProfile -ne $selected) {
    Write-Host "Auto profile applied: $appliedProfile ($decisionNote)" -ForegroundColor Yellow
}
Write-Host "Inputs: CPU=${cpuPct}% (high>=${effectiveHighCpuPct}%) MEM=${memPct}% (critical>=${CriticalMemoryPct}%) GPU=${gpuUtil}% IDECPU=${ideCpuPct}% FocusWindow=${focusWindowActive} GpuOffloadIntent=${gpuOffloadIntent} AgentRAM=${agentRam}MB Compression=${compressionMb}MB PreferGpuOffload=${PreferGpuOffload}" -ForegroundColor Gray

$env:AAS_GPU_OFFLOAD_INTENT = "$gpuOffloadIntent"
$env:AAS_FOCUS_WINDOW_ACTIVE = $(if ($focusWindowActive) { "true" } else { "false" })
$env:AAS_IDE_CPU_PERCENT = "$ideCpuPct"

$params = @{
    SessionProfile = $appliedProfile
    FallbackModel = $FallbackModel
}
if ($Persist) {
    $params["Persist"] = $true
}
if ($DryRun) {
    $params["DryRun"] = $true
}

& $sessionScript @params
