param(
    [Parameter(Mandatory = $true)]
    [string]$RepoUrl,
    [Parameter(Mandatory = $true)]
    [string]$Destination,
    [string]$Profile = "core"
)

$ErrorActionPreference = "Stop"

if (Test-Path $Destination) {
    throw "Destination already exists: $Destination"
}

Write-Host "Cloning with partial history and shallow submodules..." -ForegroundColor Cyan
git clone --filter=blob:none --recurse-submodules --shallow-submodules $RepoUrl $Destination

$sparseScript = Join-Path $Destination "scripts\workspace\apply_sparse_profile.ps1"
if (Test-Path $sparseScript) {
    Write-Host "Applying sparse profile '$Profile'..." -ForegroundColor Cyan
    & $sparseScript -Profile $Profile
} else {
    Write-Host "Sparse profile script not found in clone; skipping profile apply." -ForegroundColor Yellow
}

Write-Host "Sparse clone ready: $Destination" -ForegroundColor Green
