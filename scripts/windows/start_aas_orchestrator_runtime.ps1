param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$InstallRoot = "C:\Program Files\AAS Hub",
    [string]$ExecutablePath = "",
    [string]$StagingRoot = "",
    [string]$HealthUrl = "http://127.0.0.1:8000/health",
    [int]$HealthTimeoutSeconds = 90
)

$ErrorActionPreference = "Stop"

if (-not $ExecutablePath) {
    $ExecutablePath = Join-Path $InstallRoot "AAS Hub.exe"
}
if (-not $StagingRoot) {
    $StagingRoot = Join-Path $RepoPath "artifacts\updates"
}

$pythonExe = Join-Path $RepoPath ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

$runner = Join-Path $RepoPath "scripts\windows\aas_release_manager.py"
if (-not (Test-Path $runner)) {
    throw "Release manager script not found: $runner"
}

$startCommand = ""
if (Test-Path $ExecutablePath) {
    $startCommand = "`"$ExecutablePath`""
}
else {
    $bootScript = Join-Path $RepoPath "scripts\aas_boot_all.py"
    if (-not (Test-Path $bootScript)) {
        throw "No startup target found. Checked: $ExecutablePath and $bootScript"
    }
    $startCommand = "`"$pythonExe`" `"$bootScript`" --startup-profile headless --no-dashboard"
}

$argsList = @(
    $runner,
    "apply-latest",
    "--staging-root", $StagingRoot,
    "--start-command", $startCommand,
    "--health-url", $HealthUrl,
    "--health-timeout", "$HealthTimeoutSeconds"
)

Push-Location $RepoPath
try {
    & $pythonExe @argsList
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
