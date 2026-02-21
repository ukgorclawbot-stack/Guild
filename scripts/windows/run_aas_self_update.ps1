param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$InstallRoot = "C:\Program Files\AAS Hub",
    [string]$Manifest = "",
    [string]$Channel = "stable",
    [string]$CurrentVersion = "auto",
    [string]$AssetId = "windows-x64",
    [string]$PublicKey = "",
    [string]$PublicKeyRing = "",
    [string]$KeyId = "",
    [switch]$RequireSignature,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"

if (-not $Manifest) {
    $Manifest = $env:AAS_RELEASE_MANIFEST_URL
}
if (-not $Manifest) {
    throw "Manifest path/URL missing. Set -Manifest or AAS_RELEASE_MANIFEST_URL."
}

if (-not $PublicKey) {
    $PublicKey = $env:AAS_RELEASE_PUBLIC_KEY
}
if (-not $PublicKeyRing) {
    $PublicKeyRing = $env:AAS_RELEASE_PUBLIC_KEY_RING
}
if (-not $KeyId) {
    $KeyId = $env:AAS_RELEASE_KEY_ID
}
if (-not $RequireSignature -and $env:AAS_RELEASE_REQUIRE_SIGNATURE) {
    $normalized = $env:AAS_RELEASE_REQUIRE_SIGNATURE.Trim().ToLower()
    if (@("1", "true", "yes", "on") -contains $normalized) {
        $RequireSignature = $true
    }
}

$pythonExe = Join-Path $RepoPath ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

$runner = Join-Path $RepoPath "scripts\windows\aas_release_manager.py"
if (-not (Test-Path $runner)) {
    throw "Release manager script not found: $runner"
}

$versionResolver = Join-Path $RepoPath "scripts\windows\get_installed_runtime_version.py"

if ((-not $CurrentVersion) -or ($CurrentVersion.Trim().ToLower() -eq "auto")) {
    if (Test-Path $versionResolver) {
        try {
            $resolvedVersion = & $pythonExe $versionResolver --install-root $InstallRoot
            if ($LASTEXITCODE -eq 0 -and $resolvedVersion) {
                $CurrentVersion = $resolvedVersion.Trim()
            }
        }
        catch {
            Write-Warning "Unable to resolve current runtime version automatically: $($_.Exception.Message)"
        }
    }
    if (-not $CurrentVersion) {
        $CurrentVersion = "0.0.0"
    }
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
if ($PublicKey) {
    $checkArgs += @("--public-key", $PublicKey)
}
if ($PublicKeyRing) {
    $checkArgs += @("--public-key-ring", $PublicKeyRing)
}
if ($KeyId) {
    $checkArgs += @("--key-id", $KeyId)
}
if ($RequireSignature) {
    $checkArgs += "--require-signature"
}

Push-Location $RepoPath
try {
    Write-Host "Current runtime version: $CurrentVersion"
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
    if ($PublicKey) {
        $stageArgs += @("--public-key", $PublicKey)
    }
    if ($PublicKeyRing) {
        $stageArgs += @("--public-key-ring", $PublicKeyRing)
    }
    if ($KeyId) {
        $stageArgs += @("--key-id", $KeyId)
    }
    if ($RequireSignature) {
        $stageArgs += "--require-signature"
    }
    & $pythonExe @stageArgs 2>&1 | Tee-Object -FilePath $logFile -Append
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
