param(
  [string]$Configuration = "Release"
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
Write-Host "Validating contracts in $repoRoot (native Python validator)" -ForegroundColor Cyan
Push-Location $repoRoot
try {
  if (Get-Command python -ErrorAction SilentlyContinue) {
    & python scripts/validate_contracts.py --include-examples
  } elseif (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 scripts/validate_contracts.py --include-examples
  } else {
    Write-Host "ERROR: Python runtime not found on PATH." -ForegroundColor Red
    exit 1
  }

  if ($LASTEXITCODE -ne 0) {
    Write-Host "Contract validation failed." -ForegroundColor Red
    exit 1
  }

  Write-Host "Contract validation succeeded." -ForegroundColor Green
} catch {
  Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
  exit 1
} finally {
  Pop-Location
}
