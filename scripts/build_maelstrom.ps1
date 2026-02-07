param(
  [Parameter(Position = 0)]
  [string]$Action = "build",
  [string]$Config = "Release"
)

$validActions = @("build", "run", "clean")
if ($validActions -notcontains $Action.ToLowerInvariant()) {
  Write-Host "Usage: scripts/build_maelstrom.ps1 [build|run|clean] [-Config Release|Debug]"
  exit 1
}

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$project = Join-Path $root "Maelstrom\src\ProjectMaelstrom\ProjectMaelstrom.csproj"
if (-not (Test-Path $project)) {
  Write-Error "Project not found: $project"
  exit 1
}

$dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
if (-not $dotnet) {
  $localDotnet = Join-Path $HOME ".dotnet\dotnet.exe"
  if (Test-Path $localDotnet) {
    $dotnet = $localDotnet
  } else {
    Write-Error "dotnet not found. Install it or set DOTNET_ROOT."
    exit 1
  }
} else {
  $dotnet = $dotnet.Path
}

switch ($Action.ToLowerInvariant()) {
  "build" { & $dotnet build $project -c $Config }
  "clean" { & $dotnet clean $project -c $Config }
  "run"   { & $dotnet run --project $project -c $Config }
}

exit $LASTEXITCODE
