param(
    [int]$Top = 10,
    [switch]$CaptureIfMissing,
    [switch]$CaptureFresh,
    [switch]$CleanupSnapshots,
    [int]$CleanupKeepLatest = 40,
    [int]$CleanupMaxAgeDays = 14,
    [int]$CleanupInvalidGraceMinutes = 30,
    [switch]$CleanupDryRun
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$cleanupScript = Join-Path $projectRoot "scripts\agentic_resource_snapshot_cleanup.ps1"

function Get-LatestValidSnapshot {
    param([string]$RepoRoot)

    $candidates = Get-ChildItem (Join-Path $RepoRoot "artifacts\diagnostics\agentic_resource_snapshot_*.json") -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending

    foreach ($item in $candidates) {
        if ($item.Length -le 2) {
            continue
        }

        try {
            $raw = Get-Content $item.FullName -Raw -ErrorAction Stop
            if ([string]::IsNullOrWhiteSpace($raw)) {
                continue
            }
            $parsed = $raw | ConvertFrom-Json -ErrorAction Stop
            if (-not $parsed -or -not $parsed.system -or -not $parsed.top_memory_processes) {
                continue
            }

            return [pscustomobject]@{
                File = $item
                Payload = $parsed
            }
        } catch {
            continue
        }
    }

    return $null
}

if ($CleanupSnapshots -or $CleanupDryRun) {
    if (Test-Path -LiteralPath $cleanupScript) {
        $cleanupParams = @{
            KeepLatest = $CleanupKeepLatest
            MaxAgeDays = $CleanupMaxAgeDays
            InvalidGraceMinutes = $CleanupInvalidGraceMinutes
            Quiet = $true
        }
        if ($CleanupDryRun) {
            $cleanupParams["DryRun"] = $true
        }

        & $cleanupScript @cleanupParams | Out-Null

        if ($CleanupDryRun) {
            Write-Host "Snapshot cleanup dry-run complete (keep_latest=$CleanupKeepLatest max_age_days=$CleanupMaxAgeDays invalid_grace_minutes=$CleanupInvalidGraceMinutes)." -ForegroundColor Gray
        } else {
            Write-Host "Snapshot cleanup complete (keep_latest=$CleanupKeepLatest max_age_days=$CleanupMaxAgeDays invalid_grace_minutes=$CleanupInvalidGraceMinutes)." -ForegroundColor Gray
        }
    } else {
        Write-Host "Snapshot cleanup script not found: $cleanupScript" -ForegroundColor Yellow
    }
}

if ($CaptureFresh) {
    & (Join-Path $projectRoot "scripts\agentic_resource_snapshot.ps1") -Top $Top | Out-Null
}

$latest = Get-LatestValidSnapshot -RepoRoot $projectRoot

if (-not $latest -and $CaptureIfMissing) {
    & (Join-Path $projectRoot "scripts\agentic_resource_snapshot.ps1") -Top $Top | Out-Null
    $latest = Get-LatestValidSnapshot -RepoRoot $projectRoot
}

if (-not $latest) {
    Write-Host "No valid snapshots found. Run: bash scripts/agentic_resource_snapshot.sh -Top 10" -ForegroundColor Yellow
    exit 1
}

$snapshot = $latest.Payload

Write-Host "Snapshot: $($latest.File.Name)" -ForegroundColor Cyan
Write-Host "CPU: $($snapshot.system.cpu_percent)%  MEM: $($snapshot.system.memory_percent)%" -ForegroundColor Cyan
Write-Host "LM models loaded: $($snapshot.lmstudio.loaded_model_count)  rg active: $($snapshot.rg.process_count)" -ForegroundColor Cyan
$ideCpu = 0.0
if ($snapshot.developer_activity -and $snapshot.developer_activity.ide_cpu_percent -ne $null) {
    $ideCpu = [double]$snapshot.developer_activity.ide_cpu_percent
}
Write-Host "IDE activity CPU: $ideCpu%" -ForegroundColor Cyan
$rgGuardStatus = "unknown"
$lmGuardStatus = "unknown"
if ($snapshot.guards) {
    $rgGuardStatus = if ($snapshot.guards.rg_governor_running) { "running" } else { "not running" }
    $lmGuardStatus = if ($snapshot.guards.lm_memory_guard_running) { "running" } else { "not running" }
}
Write-Host "Guards: rg governor $rgGuardStatus, lm memory guard $lmGuardStatus" -ForegroundColor Cyan

Write-Host "Top memory processes:" -ForegroundColor Gray
$snapshot.top_memory_processes | Select-Object -First $Top ProcessName, WorkingSetMB | Format-Table -AutoSize

$recommendations = New-Object System.Collections.Generic.List[string]

if ([double]$snapshot.system.memory_percent -ge 80) {
    [void]$recommendations.Add("System RAM pressure is high. Prefer lean profile and unload stale local models.")
}

if (
    [double]$snapshot.system.cpu_percent -ge 70 -and
    $snapshot.gpus -and
    $snapshot.gpus.Count -gt 0
) {
    $avgGpu = [double](($snapshot.gpus | Measure-Object -Property util_percent -Average).Average)
    if ($avgGpu -le 30) {
        [void]$recommendations.Add("CPU is high while GPU is underused. Let adaptive profile shift toward GPU-offload mode before cloud fallback.")
    }
}

$vmmem = $snapshot.top_memory_processes | Where-Object { $_.ProcessName -eq "vmmemWSL" } | Select-Object -First 1
if ($vmmem -and [double]$vmmem.WorkingSetMB -ge 4096) {
    [void]$recommendations.Add("WSL is consuming significant RAM. Consider `wsl --shutdown` between heavy local-model sessions.")
}

$dockerProc = $snapshot.top_memory_processes | Where-Object { $_.ProcessName -match "docker|com\.docker\.backend" } | Select-Object -First 1
if ($dockerProc -and [double]$dockerProc.WorkingSetMB -ge 1024) {
    [void]$recommendations.Add("Docker backend memory is high. Consider lowering Docker Desktop memory limit for coding sessions.")
}

$lmProc = $snapshot.top_memory_processes | Where-Object { $_.ProcessName -eq "LM Studio" } | Select-Object -First 1
if ($lmProc -and [double]$lmProc.WorkingSetMB -ge 4096) {
    [void]$recommendations.Add("LM Studio is holding >4GB RAM. Keep TTL enabled and use `-UnloadOthers` in resource mode.")
}

$agentCliProc = $snapshot.top_memory_processes | Where-Object { $_.ProcessName -match "opencode-cli|Code|Kiro" } | Select-Object -First 1
if ($agentCliProc -and [double]$agentCliProc.WorkingSetMB -ge 3000) {
    [void]$recommendations.Add("Coding agent process memory is high. Reduce open workspace scope and restart heavy agent sessions periodically.")
}

$compressionProc = $snapshot.top_memory_processes | Where-Object { $_.ProcessName -eq "Memory Compression" } | Select-Object -First 1
if ($compressionProc -and [double]$compressionProc.WorkingSetMB -ge 4500) {
    [void]$recommendations.Add("Windows memory compression is elevated; this usually indicates sustained RAM pressure. Prefer cloud-first profile temporarily.")
}

if ([int]$snapshot.rg.process_count -gt 0) {
    [void]$recommendations.Add("rg.exe is active now. Keep governor running to cap priority/affinity.")
}

if ($snapshot.guards) {
    if (-not [bool]$snapshot.guards.rg_governor_running) {
        [void]$recommendations.Add("rg governor is not running. Start resource mode to tame search spikes.")
    }
    if (-not [bool]$snapshot.guards.lm_memory_guard_running) {
        [void]$recommendations.Add("LM memory guard is not running. Start resource mode to auto-unload stale model sessions under RAM pressure.")
    }
}

if ($recommendations.Count -eq 0) {
    Write-Host "Recommendations: no immediate pressure flags from this snapshot." -ForegroundColor Green
    exit 0
}

Write-Host "Recommendations:" -ForegroundColor Yellow
foreach ($rec in $recommendations) {
    Write-Host "- $rec" -ForegroundColor Yellow
}

Write-Host "Quick commands:" -ForegroundColor Gray
Write-Host "- bash scripts/apply_agentic_resource_mode.sh -Profile lean -FallbackModel 'gpt-4o-mini'" -ForegroundColor Gray
Write-Host "- bash scripts/agentic_session_profile.sh -SessionProfile cloud-first" -ForegroundColor Gray
Write-Host "- bash scripts/agentic_auto_profile.sh -Top 8" -ForegroundColor Gray
Write-Host "- bash scripts/agentic_health.sh" -ForegroundColor Gray
Write-Host "- bash scripts/apply_agentic_resource_mode.sh -Status" -ForegroundColor Gray
Write-Host "- bash scripts/agentic_resource_snapshot.sh -Top 10" -ForegroundColor Gray
Write-Host "- bash scripts/agentic_resource_snapshot_cleanup.sh -DryRun" -ForegroundColor Gray
Write-Host "- bash scripts/agentic_resource_triage.sh -Top 10 -CaptureFresh -CleanupSnapshots" -ForegroundColor Gray
