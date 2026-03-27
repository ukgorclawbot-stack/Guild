param(
    [string]$IndexDir,
    [string]$Listen = "127.0.0.1:6070"
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $IndexDir) {
    $IndexDir = Join-Path $repoRoot "artifacts\search-index"
}

$zoektWeb = Get-Command zoekt-webserver -ErrorAction SilentlyContinue
if (-not $zoektWeb) {
    $local = Join-Path $repoRoot "tools\search-index\bin\zoekt-webserver.exe"
    if (Test-Path $local) {
        $zoektWeb = Get-Item $local
    }
}

if (-not $zoektWeb) {
    throw "zoekt-webserver not found in PATH or tools/search-index/bin"
}

if (-not (Test-Path $IndexDir)) {
    throw "Index directory not found: $IndexDir"
}

Write-Host "Starting zoekt-webserver on $Listen" -ForegroundColor Cyan
Write-Host "Index directory: $IndexDir" -ForegroundColor DarkGray
& $zoektWeb -listen $Listen -index $IndexDir
