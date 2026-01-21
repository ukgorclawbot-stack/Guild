param(
    [string]$Python = "python",
    [string]$VenvPath = ".venv",
    [switch]$RunTests,
    [switch]$SkipUpgrade
)

$ErrorActionPreference = 'Stop'

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$VenvPythonWindows = Join-Path $RepoRoot $VenvPath "Scripts/python.exe"
$VenvPythonPosix = Join-Path $RepoRoot $VenvPath "bin/python"
$Requirements = Join-Path $RepoRoot "requirements.txt"
$Constraints = Join-Path $RepoRoot "constraints.txt"
$ValidateContracts = Join-Path $RepoRoot "eng/validate-contracts.ps1"

if (-not (Test-Path $VenvPythonWindows) -and -not (Test-Path $VenvPythonPosix)) {
    Write-Host "[Deps] Creating venv at $VenvPath" -ForegroundColor Cyan
    & $Python -m venv (Join-Path $RepoRoot $VenvPath)
}

$PythonExe = $Python
if (Test-Path $VenvPythonWindows) {
    $PythonExe = $VenvPythonWindows
} elseif (Test-Path $VenvPythonPosix) {
    $PythonExe = $VenvPythonPosix
}

if ($SkipUpgrade) {
    Write-Host "[Deps] Installing requirements (no upgrades)" -ForegroundColor Cyan
    & $PythonExe -m pip install -r $Requirements
} else {
    Write-Host "[Deps] Upgrading dependencies" -ForegroundColor Cyan
    & $PythonExe -m pip install --upgrade pip
    & $PythonExe -m pip install --upgrade -r $Requirements
}

Write-Host "[Deps] Writing constraints to $Constraints" -ForegroundColor Cyan
& $PythonExe -m pip freeze | Out-File -FilePath $Constraints -Encoding ascii

if ($RunTests) {
    Write-Host "[Deps] Running tests" -ForegroundColor Cyan
    & $PythonExe -m pytest
    if (Test-Path $ValidateContracts) {
        & $ValidateContracts
    }
}

Write-Host "[Deps] Done." -ForegroundColor Green
