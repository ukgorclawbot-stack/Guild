param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$InstallRoot = "C:\Program Files\AAS Hub",
    [string]$Manifest = "",
    [string]$Channel = "stable",
    [string]$CurrentVersion = "0.0.0",
    [string]$AssetId = "windows-x64",
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"

if (-not $Manifest) {
    $Manifest = $env:AAS_RELEASE_MANIFEST_URL
}
if (-not $Manifest) {
    throw "Manifest path/URL missing. Set -Manifest or AAS_RELEASE_MANIFEST_URL."
}

$pythonExe = Join-Path $RepoPath ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

$runner = Join-Path $RepoPath "scripts\windows\aas_release_manager.py"
if (-not (Test-Path $runner)) {
    throw "Release manager script not found: $runner"
}

$logDir = Join-Path $RepoPath "artifacts\updates"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$logFile = Join-Path $logDir "self_update.log"

$checkArgs = @(
    $runner,
    "check",
    "--manifest", $Manifest,
    "--current-version", $CurrentVersion,
    "--channel", $Channel,
    "--asset-id", $AssetId
)

Push-Location $RepoPath
try {
    & $pythonExe @checkArgs 2>&1 | Tee-Object -FilePath $logFile -Append
    $checkExit = $LASTEXITCODE

    if ($CheckOnly) {
        exit $checkExit
    }

    if ($checkExit -ne 10) {
        Write-Host "No update staged (check exit code $checkExit)."
        exit 0
    }

    $stageArgs = @(
        $runner,
        "stage",
        "--manifest", $Manifest,
        "--asset-id", $AssetId,
        "--install-root", $InstallRoot,
        "--staging-root", (Join-Path $RepoPath "artifacts\updates")
    )
    & $pythonExe @stageArgs 2>&1 | Tee-Object -FilePath $logFile -Append
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
