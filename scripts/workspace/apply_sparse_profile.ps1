param(
    [string]$Profile
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$profilesPath = Join-Path $repoRoot "config\workspace\sparse-profiles.json"

if (-not (Test-Path $profilesPath)) {
    throw "Sparse profile file not found: $profilesPath"
}

$profiles = Get-Content $profilesPath -Raw | ConvertFrom-Json
if (-not $Profile) {
    $Profile = $profiles.defaultProfile
}

if (-not ($profiles.profiles.PSObject.Properties.Name -contains $Profile)) {
    $available = ($profiles.profiles.PSObject.Properties.Name -join ", ")
    throw "Unknown sparse profile '$Profile'. Available: $available"
}

$status = git -C $repoRoot status --porcelain
if ($status) {
    throw "Working tree is dirty. Commit/stash changes before applying sparse profile."
}

$paths = @($profiles.profiles.$Profile)
if ($Profile -eq "full") {
    Write-Host "Applying full profile (disabling sparse-checkout)" -ForegroundColor Yellow
    git -C $repoRoot sparse-checkout disable
    return
}

if ($paths.Count -eq 0) {
    throw "Sparse profile '$Profile' has no paths configured."
}

Write-Host "Applying sparse profile '$Profile'" -ForegroundColor Cyan
git -C $repoRoot sparse-checkout init --cone
git -C $repoRoot sparse-checkout set -- $paths

Write-Host "Sparse profile '$Profile' applied." -ForegroundColor Green
