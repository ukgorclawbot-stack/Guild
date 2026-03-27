param(
    [string]$TaskName = "AAS_SearchIndex_Nightly",
    [string]$StartTime = "02:15"
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$scriptPath = Join-Path $repoRoot "scripts\workspace\index_build.ps1"

if (-not (Test-Path $scriptPath)) {
    throw "Index build script not found: $scriptPath"
}

$pwsh = (Get-Command pwsh -ErrorAction SilentlyContinue).Source
if (-not $pwsh) {
    $pwsh = (Get-Command powershell -ErrorAction SilentlyContinue).Source
}

if (-not $pwsh) {
    throw "Could not find PowerShell executable."
}

$taskCommand = "`"$pwsh`" -NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`""

Write-Host "Installing scheduled task '$TaskName' at $StartTime" -ForegroundColor Cyan
schtasks /Create /F /SC DAILY /TN $TaskName /TR $taskCommand /ST $StartTime | Out-Null

Write-Host "Task installed: $TaskName" -ForegroundColor Green
Write-Host "To run now: schtasks /Run /TN $TaskName" -ForegroundColor DarkGray
Write-Host "To remove: schtasks /Delete /TN $TaskName /F" -ForegroundColor DarkGray
