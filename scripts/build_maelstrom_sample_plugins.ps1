$ErrorActionPreference = "Stop"

param(
    [string]$Configuration = "Debug",
    [string]$RuntimeRoot = ""
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$liveProject = Join-Path $repoRoot "Maelstrom/plugins/SampleLiveBackendPlugin/SampleLiveBackendPlugin.csproj"
$replayProject = Join-Path $repoRoot "Maelstrom/plugins/SampleReplayAnalyzerPlugin/SampleReplayAnalyzerPlugin.csproj"

if (-not (Test-Path $liveProject)) { throw "Live backend project not found: $liveProject" }
if (-not (Test-Path $replayProject)) { throw "Replay analyzer project not found: $replayProject" }

dotnet build $liveProject -c $Configuration -p:EnableWindowsTargeting=true
dotnet build $replayProject -c $Configuration -p:EnableWindowsTargeting=true

if ([string]::IsNullOrWhiteSpace($RuntimeRoot)) {
    $RuntimeRoot = Join-Path $repoRoot "Maelstrom/src/ProjectMaelstrom/bin/$Configuration/net8.0-windows"
}

$liveDll = Join-Path $repoRoot "Maelstrom/plugins/SampleLiveBackendPlugin/bin/$Configuration/net8.0-windows/SampleLiveBackendPlugin.dll"
$replayDll = Join-Path $repoRoot "Maelstrom/plugins/SampleReplayAnalyzerPlugin/bin/$Configuration/net9.0-windows10.0.22621.0/SampleReplayAnalyzerPlugin.dll"
$replayManifest = Join-Path $repoRoot "Maelstrom/plugins/SampleReplayAnalyzerPlugin/plugin.manifest.json"

if (-not (Test-Path $liveDll)) { throw "Live backend DLL not found: $liveDll" }
if (-not (Test-Path $replayDll)) { throw "Replay analyzer DLL not found: $replayDll" }
if (-not (Test-Path $replayManifest)) { throw "Replay analyzer manifest not found: $replayManifest" }

$liveDest = Join-Path $RuntimeRoot "plugins/live-backends"
$replayDest = Join-Path $RuntimeRoot "Scripts/.cache/plugins/SampleReplayAnalyzer"

New-Item -ItemType Directory -Force -Path $liveDest | Out-Null
New-Item -ItemType Directory -Force -Path $replayDest | Out-Null

Copy-Item -Force $liveDll $liveDest
Copy-Item -Force $replayDll $replayDest
Copy-Item -Force $replayManifest $replayDest

Write-Host "Installed live backend to: $liveDest"
Write-Host "Installed replay analyzer to: $replayDest"
