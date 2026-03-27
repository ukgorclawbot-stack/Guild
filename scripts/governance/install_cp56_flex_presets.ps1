param(
    [switch]$AtLogon,
    [switch]$RunNow,
    [switch]$Remove,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$installer = Join-Path $scriptDir "install_cp56_flex_scheduler.ps1"

if (-not (Test-Path $installer)) {
    throw "Missing installer script: $installer"
}

$presetSpecs = @(
    [pscustomobject]@{
        TaskName = "AAS_CP56_SteadyMatrix_15m"
        Mode = "matrix"
        Profile = "steady"
        Profiles = "steady,observe,cp6-pulse"
        EveryMinutes = 15
        SkipStrictBaseline = $false
        SkipPostVerify = $false
    },
    [pscustomobject]@{
        TaskName = "AAS_CP56_ObserveLoop_5m"
        Mode = "loop"
        Profile = "observe"
        Profiles = "steady,observe,cp6-pulse"
        EveryMinutes = 5
        SkipStrictBaseline = $false
        SkipPostVerify = $false
    },
    [pscustomobject]@{
        TaskName = "AAS_CP56_DispatchOnly_20m"
        Mode = "loop"
        Profile = "dispatch-only"
        Profiles = "steady,observe,cp6-pulse"
        EveryMinutes = 20
        SkipStrictBaseline = $true
        SkipPostVerify = $true
    }
)

foreach ($spec in $presetSpecs) {
    $invokeArgs = @{
        TaskName = $spec.TaskName
        Mode = $spec.Mode
        Profile = $spec.Profile
        Profiles = $spec.Profiles
        EveryMinutes = [int]$spec.EveryMinutes
    }

    if ($AtLogon) {
        $invokeArgs.AtLogon = $true
    }
    if ($RunNow) {
        $invokeArgs.RunNow = $true
    }
    if ($Remove) {
        $invokeArgs.Remove = $true
    }
    if ($spec.SkipStrictBaseline) {
        $invokeArgs.SkipStrictBaseline = $true
    }
    if ($spec.SkipPostVerify) {
        $invokeArgs.SkipPostVerify = $true
    }
    if ($DryRun) {
        $invokeArgs.DryRun = $true
    }

    Write-Host "[cp56-presets] applying $($spec.TaskName)" -ForegroundColor Cyan
    & $installer @invokeArgs
}

Write-Host "[cp56-presets] done" -ForegroundColor Green
