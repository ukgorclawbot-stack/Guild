param(
    [ValidateSet("coding", "heavy-local-inference", "cloud-first")]
    [string]$SessionProfile = "coding",
    [string]$FallbackModel = "gpt-4o-mini",
    [switch]$Persist,
    [switch]$DryRun,
    [switch]$Status,
    [switch]$StopBackgroundGuards
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$modeScript = Join-Path $scriptDir "apply_agentic_resource_mode.ps1"

if (-not (Test-Path $modeScript)) {
    throw "Missing script: $modeScript"
}

if ($Status) {
    & $modeScript -Status
    exit 0
}

if ($StopBackgroundGuards) {
    if ($DryRun) {
        & $modeScript -StopBackgroundGuards -DryRun
    } else {
        & $modeScript -StopBackgroundGuards
    }
    exit 0
}

$params = @{
    FallbackModel = $FallbackModel
    SessionTag = $SessionProfile
}

switch ($SessionProfile) {
    "coding" {
        $params["Profile"] = "lean"
        $params["PreferLocal"] = $true
        $params["CpuThreshold"] = 80
        $params["MemoryThreshold"] = 88
        $params["GpuUtilThreshold"] = 85
        $params["GpuMemoryThreshold"] = 90
        $params["CpuSoft"] = $true
        $params["CpuSoftGpuUtilMax"] = 55
        $params["CpuSoftGpuMemoryMax"] = 70
        $params["RgPriority"] = "BelowNormal"
        $params["RgMaxCores"] = 2
        $params["RgPollMs"] = 250
        $params["LmMemoryGuardThreshold"] = 80
        $params["LmMemoryGuardCriticalThreshold"] = 90
        $params["LmMemoryGuardPollSec"] = 45
    }
    "heavy-local-inference" {
        $params["Profile"] = "balanced"
        $params["PreferLocal"] = $true
        $params["CpuThreshold"] = 94
        $params["MemoryThreshold"] = 95
        $params["GpuUtilThreshold"] = 97
        $params["GpuMemoryThreshold"] = 97
        $params["CpuSoft"] = $true
        $params["CpuSoftGpuUtilMax"] = 85
        $params["CpuSoftGpuMemoryMax"] = 92
        $params["RgPriority"] = "BelowNormal"
        $params["RgMaxCores"] = 3
        $params["RgPollMs"] = 250
        $params["LmMemoryGuardThreshold"] = 90
        $params["LmMemoryGuardCriticalThreshold"] = 95
        $params["LmMemoryGuardPollSec"] = 30
    }
    "cloud-first" {
        $params["Profile"] = "lean"
        $params["PreferLocal"] = $false
        $params["NoLocalModelLoad"] = $true
        $params["CpuThreshold"] = 80
        $params["MemoryThreshold"] = 88
        $params["GpuUtilThreshold"] = 85
        $params["GpuMemoryThreshold"] = 90
        $params["CpuSoft"] = $false
        $params["RgPriority"] = "BelowNormal"
        $params["RgMaxCores"] = 2
        $params["RgPollMs"] = 250
        $params["NoLmMemoryGuard"] = $true
    }
}

if ($Persist) {
    $params["Persist"] = $true
}
if ($DryRun) {
    $params["DryRun"] = $true
}

Write-Host "Applying session profile: $SessionProfile" -ForegroundColor Cyan
& $modeScript @params
