param(
  [string]$Configuration = "Release"
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Validating contracts in $repoRoot" -ForegroundColor Cyan

$toolProject = Join-Path $repoRoot "Workbench\Tools\MaelstromToolkit\MaelstromToolkit.csproj"
if (!(Test-Path $toolProject)) {
  throw "MaelstromToolkit not found at $toolProject"
}

try {
  & dotnet run --project $toolProject -c $Configuration -- contracts validate --root $repoRoot
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Contract validation failed." -ForegroundColor Red
    exit 1
  }
  Write-Host "Contract validation succeeded." -ForegroundColor Green
} catch {
  Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
  exit 1
}
