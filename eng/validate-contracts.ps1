param(
  [string]$Configuration = "Release"
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Validating contracts in $repoRoot" -ForegroundColor Cyan

$toolCandidates = @(
  (Join-Path $repoRoot "Workbench\Tools\MaelstromToolkit\MaelstromToolkit.csproj"),
  (Join-Path $repoRoot "Tools\MaelstromToolkit\MaelstromToolkit.csproj")
)

$toolProject = $toolCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $toolProject) {
  Write-Host "MaelstromToolkit not found; skipping contract validation in this environment." -ForegroundColor Yellow
  exit 0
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
