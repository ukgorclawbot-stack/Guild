#!/usr/bin/env pwsh
<#
.SYNOPSIS
Starts the Guild Orchestration Director - Phase 5 Culmination

.DESCRIPTION
Launches the intelligent orchestration director that integrates all AAS components:
- Resource monitoring
- Context gathering
- Multi-agent decision council
- Federation coordination
- Dynamic workflow adaptation

.PARAMETER Interval
Monitoring interval in seconds (default: 60)

.PARAMETER Background
Run as background process

.EXAMPLE
.\start_orchestration_director.ps1

.EXAMPLE
.\start_orchestration_director.ps1 -Interval 30 -Background
#>

param(
    [int]$Interval = 60,
    [int]$Slot = 1,
    [int]$TransitionCooldownSec = 900,
    [switch]$DryRun,
    [switch]$Background
)

$ErrorActionPreference = "Stop"

# Resolve paths
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$aasRoot = Split-Path -Parent (Split-Path -Parent $scriptDir)
$pythonExe = Join-Path $aasRoot ".venv\Scripts\python.exe"
$directorScript = Join-Path $aasRoot "scripts\guild_orchestration_director.py"

# Validate paths
if (-not (Test-Path $pythonExe)) {
    Write-Error "Python executable not found: $pythonExe"
    exit 1
}

if (-not (Test-Path $directorScript)) {
    Write-Error "Director script not found: $directorScript"
    exit 1
}

Write-Host "=" "=" 80
Write-Host "Guild Orchestration Director - Phase 5 Autonomy & Evolution"
Write-Host "=" "=" 80
Write-Host "Repository: $aasRoot"
Write-Host "Interval: $Interval seconds"
Write-Host "Slot: $Slot"
Write-Host "Transition cooldown: $TransitionCooldownSec sec"
Write-Host "DryRun: $DryRun"
Write-Host "Background: $Background"
Write-Host ""

# Build command
$args = @(
    $directorScript,
    "--repo-root", $aasRoot,
    "--interval", $Interval,
    "--slot", $Slot,
    "--transition-cooldown-sec", $TransitionCooldownSec
)

if ($DryRun) {
    $args += "--dry-run"
}

if ($Background) {
    Write-Host "Starting orchestration director in background..."
    $process = Start-Process -FilePath $pythonExe -ArgumentList $args -NoNewWindow -PassThru
    Write-Host "✅ Orchestration director started (PID: $($process.Id))"
    Write-Host ""
    Write-Host "To monitor: Get-Process -Id $($process.Id)"
    Write-Host "To stop: Stop-Process -Id $($process.Id)"
} else {
    Write-Host "Starting orchestration director (press Ctrl+C to stop)..."
    Write-Host ""
    & $pythonExe @args
}
